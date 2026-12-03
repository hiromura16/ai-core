"""Deploy tested Foundation R revisions into an explicitly configured Compose project."""

import argparse
import fcntl
import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

HOME = Path.home()
CHECKOUT = Path(os.environ.get("FOUNDATION_R_CHECKOUT", HOME / "workspaces/lakehouse-foundation-R"))
STATE = HOME / ".local/state/foundation-r-cd"
SITE_ENV = Path(os.environ.get("FOUNDATION_R_SITE_ENV", HOME / ".config/foundation-r/site.env"))
TOOLS_ENV = Path(os.environ.get("FOUNDATION_R_TOOLS_ENV", HOME / ".config/foundation-r/tools.env"))
NETWORK_OVERRIDE = Path(os.environ.get("FOUNDATION_R_NETWORK_OVERRIDE", HOME / ".config/foundation-r/compose.host.yaml"))
PROJECT = os.environ.get("FOUNDATION_R_PROJECT", "lakehouse-foundation-r")
REPOSITORY = os.environ.get("FOUNDATION_R_REPOSITORY", "")
IMAGE_PREFIX = os.environ.get("FOUNDATION_R_IMAGE_PREFIX", "foundation-r-host")
DOCKER = ("sudo", "-n", "docker")
SERVICES = (
    "catalog-db",
    "storage",
    "catalog",
    "lakehouse",
    "read-api",
    "health-relay",
    "blackbox",
    "prometheus",
    "grafana",
    "ops-proxy",
    "data-browser",
    "openobserve",
    "observe-forwarder",
    "influxdb3",
    "influx-explorer",
    "tools-portal",
)


def output(*command: str, cwd: Path | None = None) -> str:
    """Capture command output for local comparison."""
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def revision_has_passed(revision: str) -> bool:
    """Use existing GitHub CI as a read-only eligibility check."""
    pages = json.loads(
        output(
            "gh",
            "api",
            "--paginate",
            "--slurp",
            "--method",
            "GET",
            f"repos/{REPOSITORY}/actions/runs",
            "-f",
            "branch=main",
            "-f",
            "event=push",
            "-f",
            f"head_sha={revision}",
            "-f",
            "per_page=100",
        )
    )
    runs = [run for page in pages for run in page["workflow_runs"]]
    if not any(run["path"].split("@", 1)[0] == ".github/workflows/validate.yml" for run in runs):
        return False
    return all(run["conclusion"] in {"success", "skipped", "neutral"} for run in runs)


def prepare_release(revision: str) -> Path:
    """Stage an immutable checkout while keeping the operator's checkout intact."""
    releases = STATE / "releases"
    releases.mkdir(exist_ok=True)
    release = releases / revision
    if not release.exists():
        with tempfile.TemporaryDirectory(
            dir=releases, prefix=".candidate-"
        ) as temporary:
            stage = Path(temporary) / "source"
            stage.mkdir()
            archive = Path(temporary) / "source.tar"
            subprocess.run(
                ["git", "-C", CHECKOUT, "archive", "-o", archive, revision], check=True
            )
            with tarfile.open(archive) as source:
                source.extractall(stage, filter="data")
            stage.rename(release)
    return release


def compose(release: Path, *overrides: Path) -> tuple:
    gold_link = STATE / "compose.ai-core.yaml"
    files = (
        release / "compose.yaml",
        release / "compose.gui.yaml",
        release / "compose.tools.yaml",
        NETWORK_OVERRIDE,
        *((gold_link,) if gold_link.is_file() else ()),
        *overrides,
    )
    return (
        *DOCKER,
        "compose",
        "--parallel",
        "1",
        "--project-directory",
        release,
        "--project-name",
        PROJECT,
        "--env-file",
        SITE_ENV,
        "--env-file",
        TOOLS_ENV,
        "--profile",
        "tools-metrics",
        *(item for path in files for item in ("-f", path)),
    )


def containers(include_stopped: bool = False) -> dict:
    flags = ("-a",) if include_stopped else ()
    ids = output(
        *DOCKER, "ps", *flags, "-q", "--filter", f"label=com.docker.compose.project={PROJECT}"
    ).splitlines()
    if not ids:
        raise RuntimeError("The existing Foundation R project is required")
    return {
        item["Config"]["Labels"]["com.docker.compose.service"]: item
        for item in json.loads(output(*DOCKER, "inspect", *ids))
        if item["Config"]["Labels"].get("com.docker.compose.oneoff", "").lower()
        != "true"
        and (
            item["State"]["Running"]
            or item["Config"]["Labels"]["com.docker.compose.service"] in SERVICES
        )
    }


def published_ports(service: dict) -> set:
    return {
        (
            port.get("host_ip", "0.0.0.0"),
            str(port["published"]),
            f"{port['target']}/{port.get('protocol', 'tcp')}",
        )
        for port in service.get("ports", [])
    }


def check_layout(model: dict, live: dict) -> None:
    """Catch changes to the service set, state mounts, or listening addresses."""
    if set(live) != set(SERVICES):
        raise RuntimeError("Active services differ from the deployment inventory")
    services = model["services"]
    if not services.keys().isdisjoint({"n8n", "tools-db"}):
        raise RuntimeError("Waiting for the Foundation R n8n removal on main")
    for name in SERVICES:
        requested = services[name]
        previous = live[name]
        bound = {
            (entry["HostIp"] or "0.0.0.0", entry["HostPort"], container_port)
            for container_port, entries in (
                previous["HostConfig"]["PortBindings"] or {}
            ).items()
            for entry in entries
        }
        if name == "tools-portal":
            # The removed n8n reverse proxy was the sole listener on 8061.
            bound = {binding for binding in bound if binding[2] != "8061/tcp"}
        if published_ports(requested) != bound:
            raise RuntimeError(f"Port bindings would change for {name}")
        expected = {
            (
                mount["type"],
                model["volumes"][mount["source"]]["name"]
                if mount["type"] == "volume"
                else mount["source"],
                mount["target"],
            )
            for mount in requested.get("volumes", [])
            if not mount.get("read_only", False)
            and mount.get("source")
            and mount["type"] in {"bind", "volume"}
        }
        destinations = {target for _, _, target in expected}
        mounted = {
            (
                mount["Type"],
                mount["Name"] if mount["Type"] == "volume" else mount["Source"],
                mount["Destination"],
            )
            for mount in previous["Mounts"]
            if mount["RW"]
            and mount["Type"] in {"bind", "volume"}
            # Up keeps image-declared anonymous volumes on container replacement.
            and (
                mount["Type"] != "volume"
                or mount["Destination"] in destinations
                or not re.fullmatch(r"[0-9a-f]{64}", mount["Name"])
            )
        }
        if mounted != expected:
            raise RuntimeError(f"Writable storage would change for {name}")


def health() -> None:
    with urlopen("http://127.0.0.1:18502/health", timeout=8) as response:
        state = json.load(response)
    if not state["ready"] or state["busy"] or state["blocked"]:
        raise RuntimeError("Foundation R must be ready and idle for deployment")


def atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".next")
    temporary.write_text(json.dumps(value) + "\n", encoding="utf-8")
    temporary.replace(path)


def image_overrides(model: dict, revision: str, release: Path) -> Path:
    services = {}
    for name in SERVICES:
        service = model["services"][name]
        settings = {"labels": {"org.opencontainers.image.revision": revision}}
        if service.get("build"):
            settings["image"] = f"{IMAGE_PREFIX}/{name}:{revision}"
        services[name] = settings
    overrides = release / ".host-images.json"
    atomic_json(overrides, {"services": services})
    return overrides


def backup_database(revision: str) -> None:
    backups = STATE / "backups"
    backups.mkdir(exist_ok=True)
    final = backups / f"{revision}-catalog.dump"
    if final.is_file():
        return
    with tempfile.NamedTemporaryFile(
        dir=backups, prefix=".catalog-", delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            subprocess.run(
                (
                    *DOCKER,
                    "exec",
                    f"{PROJECT}-catalog-db-1",
                    "sh",
                    "-ec",
                    'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
                ),
                stdout=stream,
                check=True,
            )
            with temporary.open("rb") as dump:
                if dump.read(5) != b"PGDMP":
                    raise RuntimeError("Catalog database backup is invalid")
            temporary.replace(final)
        finally:
            temporary.unlink(missing_ok=True)


def deploy(revision: str, mode: str, *, resume: bool = False) -> None:
    release = prepare_release(revision)
    base = compose(release)
    model = json.loads(output(*base, "config", "--format", "json"))
    if mode == "deploy" and not model["services"].keys().isdisjoint(
        {"n8n", "tools-db"}
    ):
        print(f"Waiting for Foundation R n8n removal on main ({revision})", flush=True)
        return
    live = containers(include_stopped=resume)
    check_layout(model, live)
    if not resume:
        health()
    print(
        f"Existing ports, services and writable mounts validated for {revision}",
        flush=True,
    )
    if mode == "validate":
        return

    overrides = image_overrides(model, revision, release)
    command = compose(release, overrides)
    builds = tuple(name for name in SERVICES if model["services"][name].get("build"))
    standalone = tuple(name for name in SERVICES if name not in builds)
    subprocess.run(
        (*command, "pull", "--quiet", "--policy", "missing", *standalone), check=True
    )
    subprocess.run((*command, "build", *builds), check=True)
    if mode == "stage":
        print(f"Staged Foundation R images for {revision}", flush=True)
        return
    pending = STATE / "pending.json"
    if not resume:
        health()
        backup_database(revision)
        atomic_json(pending, {"revision": revision})
    # The catalog must see storage and its database before its first health check.
    startup = (*command, "up", "-d", "--no-deps", "--no-build", "--wait", "--wait-timeout", "240")
    for batch in (
        ("catalog-db", "storage"),
        ("catalog",),
        tuple(name for name in SERVICES if name not in {"catalog-db", "storage", "catalog"}),
    ):
        # A container left in Created can be missing Compose-injected configs.
        recreate = tuple(
            name for name in batch
            if resume and live[name]["State"]["Status"] in {"created", "restarting"}
        )
        if recreate:
            subprocess.run((*startup, "--force-recreate", *recreate), check=True)
        remaining = tuple(name for name in batch if name not in recreate)
        if remaining:
            subprocess.run((*startup, *remaining), check=True)
    health()
    deployed = containers()
    assert all(
        deployed[name]["Config"]["Labels"].get("org.opencontainers.image.revision")
        == revision
        for name in SERVICES
    )
    atomic_json(STATE / "deployed.json", {"revision": revision})
    pending.unlink(missing_ok=True)
    print(f"Deployed Foundation R {revision}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    preparatory = parser.add_mutually_exclusive_group()
    preparatory.add_argument("--validate-revision")
    preparatory.add_argument("--stage-revision")
    args = parser.parse_args()
    host_file = STATE / "allowed-host"
    if not host_file.is_file() or output("hostname", "-s") != host_file.read_text().strip():
        parser.error("This host is not configured for automatic deployment")
    if not REPOSITORY:
        parser.error("Set FOUNDATION_R_REPOSITORY in the host configuration")
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "deploy.lock").open("w") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Foundation R preparation or deployment is already running.", flush=True)
            return
        if args.validate_revision or args.stage_revision:
            revision = output(
                "git",
                "-C",
                str(CHECKOUT),
                "rev-parse",
                "--verify",
                "--end-of-options",
                args.validate_revision or args.stage_revision,
            )
            deploy(revision, mode="validate" if args.validate_revision else "stage")
            return
        subprocess.run(
            ("git", "-C", CHECKOUT, "fetch", "--quiet", "origin", "main"), check=True
        )
        revision = output("git", "-C", str(CHECKOUT), "rev-parse", "origin/main")
        pending = STATE / "pending.json"
        if pending.is_file():
            interrupted = json.loads(pending.read_text())["revision"]
            print(f"Resuming Foundation R {interrupted}", flush=True)
            deploy(interrupted, mode="deploy", resume=True)
            if interrupted != revision:
                return
        record = STATE / "deployed.json"
        if record.is_file():
            previous = json.loads(record.read_text())["revision"]
            if previous == revision:
                print(f"Already deployed Foundation R {revision}", flush=True)
                return
            subprocess.run(
                (
                    "git",
                    "-C",
                    CHECKOUT,
                    "merge-base",
                    "--is-ancestor",
                    previous,
                    revision,
                ),
                check=True,
            )
        if not revision_has_passed(revision):
            print(f"Waiting for Foundation R main CI for {revision}", flush=True)
            return
        deploy(revision, mode="deploy")
        if not output("git", "-C", str(CHECKOUT), "status", "--porcelain"):
            subprocess.run(
                ("git", "-C", CHECKOUT, "merge", "--ff-only", revision), check=True
            )


if __name__ == "__main__":
    main()
