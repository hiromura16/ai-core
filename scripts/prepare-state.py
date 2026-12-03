"""Create private configuration for a new Foundation AI deployment."""

import argparse
import os
from pathlib import Path
import secrets


def write_settings(path: Path, options: dict[str, str], secret_keys: tuple[str, ...]) -> None:
    """Generate initial secrets without replacing existing configuration."""
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return
    options.update({name: secrets.token_hex(32) for name in secret_keys})
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        for name, value in options.items():
            stream.write(f"{name}={value}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    args = parser.parse_args()
    state = args.state.resolve()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    dify = state / "dify"
    if not (dify / "docker-compose.yaml").is_file():
        parser.error("Dify's pinned release must be prepared first")
    write_settings(state / "n8n.env", {}, ("N8N_DB_PASSWORD", "N8N_ENCRYPTION_KEY"))
    write_settings(
        state / "models.env",
        {"LITELLM_MASTER_KEY": "sk-" + secrets.token_hex(32)},
        ("WEBUI_SECRET_KEY",),
    )
    write_settings(
        dify / ".env",
        {
            "COMPOSE_PROFILES": "qdrant,postgresql",
            "VECTOR_STORE": "qdrant",
            "CELERY_WORKER_AMOUNT": "1",
            "SERVER_WORKER_AMOUNT": "1",
            "DIFY_AGENT_SERVER_SECRET_KEY": secrets.token_urlsafe(32),
        },
        (
            "SECRET_KEY",
            "DB_PASSWORD",
            "REDIS_PASSWORD",
            "SANDBOX_API_KEY",
            "QDRANT_API_KEY",
            "PLUGIN_DAEMON_KEY",
            "PLUGIN_DIFY_INNER_API_KEY",
            "DIFY_AGENT_API_TOKEN",
            "DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN",
        ),
    )


if __name__ == "__main__":
    main()
