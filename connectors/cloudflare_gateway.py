"""Run an explicit synthetic Workers AI check through Cloudflare AI Gateway."""

import argparse
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from foundation_r import NoRedirect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--gateway", default="foundation-ai")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{32}", args.account):
        parser.error("Pass the Cloudflare account ID.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", args.gateway):
        parser.error("Pass a valid gateway identifier.")
    try:
        token = args.token_file.expanduser().read_text(encoding="utf-8").strip()
    except OSError:
        parser.exit(1, "Cloudflare token file is unavailable.\n")
    if not token or not token.isascii() or any(character.isspace() for character in token):
        parser.error("Pass a file containing the scoped Cloudflare token.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{args.account}/ai/v1/chat/completions"
    payload = {"model": "@cf/meta/llama-3.1-8b-instruct", "messages": [
        {"role": "user", "content": "Reply with one word: ready."}
    ], "max_tokens": 12}
    request = Request(url, data=json.dumps(payload).encode(), headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "cf-aig-gateway-id": args.gateway,
        "cf-aig-skip-cache": "true",
        "cf-aig-collect-log": "false",
        "cf-aig-collect-log-payload": "false",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            result = json.load(response)
        print(result["choices"][0]["message"]["content"])
    except HTTPError as error:
        parser.exit(1, f"Cloudflare AI Gateway returned HTTP {error.code}.\n")
    except (URLError, ValueError, KeyError, IndexError):
        parser.exit(1, "Cloudflare AI Gateway response could not be verified.\n")


if __name__ == "__main__":
    main()
