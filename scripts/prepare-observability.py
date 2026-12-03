"""Prepare private credentials and loadable Compose config files for observability."""

import argparse
from pathlib import Path
import fcntl
import os
import secrets
import shutil


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "deploy/observability"


def write_config(path: Path, contents: str, mode: int) -> None:
    temporary = path.with_name(f".{path.name}.next")
    temporary.write_text(contents)
    temporary.chmod(mode)
    temporary.replace(path)


def prepare(state: Path) -> None:
    os.umask(0o077)
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state.stat().st_mode & 0o077:
        raise SystemExit("Use a private observability state directory (mode 0700).")
    with (state / ".prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        grafana = state / "grafana.env"
        if not grafana.exists():
            write_config(grafana, f"GF_SECURITY_ADMIN_PASSWORD={secrets.token_urlsafe(32)}\n", 0o600)
        openobserve = state / "openobserve.env"
        if not openobserve.exists():
            write_config(openobserve, (
                "ZO_ROOT_USER_EMAIL=metrics-admin@example.invalid\n"
                f"ZO_ROOT_USER_PASSWORD=Aa0!{secrets.token_urlsafe(32)}\n"
            ), 0o600)
        values = dict(line.split("=", 1) for line in openobserve.read_text().splitlines() if "=" in line)
        auth = state / "auth"
        auth.mkdir(mode=0o700, exist_ok=True)
        write_config(auth / "username", values["ZO_ROOT_USER_EMAIL"] + "\n", 0o444)
        write_config(auth / "password", values["ZO_ROOT_USER_PASSWORD"] + "\n", 0o444)
        public = state / "public-config"
        public.mkdir(mode=0o755, exist_ok=True)
        for item in SOURCE.rglob("*"):
            if not item.is_file() or item.suffix not in {".yaml", ".json"}:
                continue
            output = public / item.relative_to(SOURCE)
            output.parent.mkdir(parents=True, exist_ok=True)
            directory = output.parent
            while directory != state:
                directory.chmod(0o755)
                directory = directory.parent
            shutil.copyfile(item, output)
            output.chmod(0o644)
        write_config(public / "prometheus-with-openobserve.yaml",
                     (SOURCE / "prometheus.yaml").read_text() + "\n" + (SOURCE / "openobserve-write.yaml").read_text(),
                     0o644)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    args = parser.parse_args()
    state = args.state.expanduser().resolve()
    if state.is_relative_to(ROOT):
        parser.error("Place the observability state outside the repository.")
    prepare(state)
