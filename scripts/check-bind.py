"""確認用設定で、公開ポートの IPv4 待受以外が変わらないことを検査する。"""

import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = "127.0.0.1"
PORTS = {"n8n": (18878, 5678), "open-webui": (18881, 8080), "litellm": (18882, 4000)}


def render(state: Path, bind: str | None, *, dify: bool) -> dict:
    if dify:
        directory = state / "dify"
        files = ["--env-file", directory / ".env", "-f", directory / "docker-compose.yaml",
                 "-f", ROOT / "deploy/dify.override.yaml"]
    else:
        files = ["--env-file", state / "n8n.env", "--env-file", state / "models.env",
                 "-f", ROOT / "compose.yaml"]
    environment = os.environ.copy()
    environment.pop("AI_BIND_IP", None)
    if bind is not None:
        environment["AI_BIND_IP"] = bind
    result = subprocess.run(
        ["docker", "compose", *files, "config", "--format", "json"],
        capture_output=True, check=True, text=True, cwd=ROOT, env=environment, timeout=60,
    )
    return json.loads(result.stdout)


def check_ports(config: dict, address: str, expected: dict[str, tuple[int, int]]) -> None:
    if missing := expected.keys() - config["services"].keys():
        raise SystemExit("Missing bind mappings: " + ", ".join(sorted(missing)))
    for name, service in config["services"].items():
        ports = service.get("ports", [])
        if name not in expected:
            if ports:
                raise SystemExit(f"Unexpected published ports: {name}")
            continue
        host, target = expected[name]
        if len(ports) != 1 or (
            ports[0].get("host_ip"),
            int(ports[0]["published"]),
            ports[0]["target"],
            ports[0]["protocol"],
        ) != (address, host, target, "tcp"):
            raise SystemExit(f"Unexpected bind mapping: {name}")


def check_launcher_rejects_unsafe_address(state: Path) -> None:
    for value in ("not-an-address", "8.8.8.8"):
        result = subprocess.run(
            ["bash", ROOT / "scripts/compose-stack.sh", state, "config"],
            capture_output=True, text=True, cwd=ROOT,
            env=os.environ | {"AI_BIND_IP": value}, timeout=60,
        )
        if result.returncode != 2 or "AI_BIND_IP must be" not in result.stderr:
            raise SystemExit("The launcher did not reject an invalid or public bind address.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    state = parser.parse_args().state.resolve()
    for bind in (None, "0.0.0.0", "192.168.123.45"):
        expected = bind or DEFAULT
        check_ports(render(state, bind, dify=False), expected, PORTS)
        check_ports(render(state, bind, dify=True), expected, {"nginx": (18880, 80)})
    check_launcher_rejects_unsafe_address(state)
    print("Verified default, wildcard and private binds; launcher rejected invalid and public addresses.")


if __name__ == "__main__":
    main()
