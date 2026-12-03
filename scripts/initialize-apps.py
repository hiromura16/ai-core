"""Create initial Dify and Open WebUI accounts and save the generated credentials."""

import argparse
import json
import os
from pathlib import Path
import secrets
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request(port: int, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = Request(f"http://127.0.0.1:{port}{path}", data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=15) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"{path} returned HTTP {error.code}") from None
    except URLError:
        raise RuntimeError(f"Can't reach the local service at port {port}") from None


def settings(path: Path, email: str) -> dict:
    if path.exists():
        credentials = json.loads(path.read_text(encoding="utf-8"))
        if credentials["email"] != email:
            raise RuntimeError("The private credentials file is already assigned to a different owner.")
        return credentials
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    credentials = {
        "email": email,
        **{app: "Ai1!" + secrets.token_urlsafe(27) for app in ("dify", "open_webui")},
    }
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(credentials, stream, indent=2)
        stream.write("\n")
    return credentials


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--app", choices=("dify", "open-webui", "both"), default="both")
    parser.add_argument("--dify-port", type=int, default=18880)
    parser.add_argument("--webui-port", type=int, default=18881)
    args = parser.parse_args()
    owner = {"email": args.email, "name": "Foundation AI"}
    path = args.state.expanduser() / "admin-credentials.json"
    credentials = settings(path, args.email)
    if args.app in {"both", "dify"}:
        setup = request(args.dify_port, "/console/api/setup")
        if setup.get("step") == "not_started":
            request(args.dify_port, "/console/api/setup", {**owner, "password": credentials["dify"], "language": "ja-JP"})
            print("Dify administrator created.")
        elif setup.get("step") == "finished":
            print("Dify is already initialized.")
        else:
            raise RuntimeError("Unrecognized Dify setup state")
    if args.app in {"both", "open-webui"}:
        config = request(args.webui_port, "/api/config")
        if config.get("onboarding") is True:
            user = request(args.webui_port, "/api/v1/auths/signup", {**owner, "password": credentials["open_webui"]})
            if user.get("role") != "admin":
                raise RuntimeError("Open WebUI did not assign the first administrator role")
            print("Open WebUI administrator created.")
        elif config.get("onboarding") is False:
            print("Open WebUI is already initialized.")
        else:
            raise RuntimeError("Unrecognized Open WebUI setup state")
    print(f"Private credentials file: {path}")


if __name__ == "__main__":
    main()
