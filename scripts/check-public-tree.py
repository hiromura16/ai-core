"""Reject private files and optionally check unpublished operator deny terms."""

import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess


PRIVATE_DIRS = {
    ".aws", ".git", ".ipynb_checkpoints", ".runtime", ".ssh", ".venv",
    "__pycache__", "node_modules", "secrets",
}
PRIVATE_NAMES = {
    ".netrc", ".npmrc", "admin-credentials.json", "allowed-host",
    "id_ed25519", "id_rsa", "private-terms.txt",
}
PRIVATE_SUFFIXES = {".crt", ".dump", ".env", ".jks", ".key", ".p12", ".pem", ".pfx", ".sqlite", ".sqlite3", ".token"}


def private(path: str) -> bool:
    file = PurePosixPath(path.lower())
    return (
        bool(PRIVATE_DIRS.intersection(file.parts))
        or file.name in PRIVATE_NAMES
        or ".sqlite3-" in file.name
        or (file.name.startswith(".env") and file.name != ".env.example")
        or file.suffix in PRIVATE_SUFFIXES
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree")
    parser.add_argument("--denylist", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40,64}", args.tree):
        parser.error("Expected a verified Git tree hash")
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "--name-only", args.tree]
    ).decode(errors="surrogateescape").split("\0")
    rejected = [path for path in paths if path and private(path)]
    if rejected:
        raise SystemExit(f"Publication check blocked {len(rejected)} private or generated path(s).")
    if args.denylist:
        lines = args.denylist.read_text(encoding="utf-8").splitlines()
        if not lines or any(not line.strip() for line in lines):
            parser.error("The private denylist must contain a literal term on each line.")
        names = "\0".join(paths).casefold()
        if any(term.casefold() in names for term in lines):
            raise SystemExit("Publication blocked: a filename contains a private deployment term.")
        result = subprocess.run(
            ["git", "grep", "-q", "-a", "-F", "-i", "-f", str(args.denylist), args.tree, "--"],
            check=False,
        )
        if result.returncode == 0:
            raise SystemExit("Publication blocked: a private deployment term is present.")
        if result.returncode != 1:
            raise SystemExit("Private deployment term check failed.")


if __name__ == "__main__":
    main()
