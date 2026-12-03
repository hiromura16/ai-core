"""Read public or authorized GitHub repository metadata using GitHub CLI."""

import argparse
import json
import re
import subprocess


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="OWNER/REPOSITORY")
    parser.add_argument("--commits", type=int, choices=range(1, 21), default=3)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("Use OWNER/REPOSITORY")
    endpoint = f"repos/{args.repository}/commits?per_page={args.commits}"
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", endpoint],
        check=True,
        capture_output=True,
        text=True,
    )
    commits = json.loads(result.stdout)
    print(json.dumps([
        {"sha": row["sha"], "subject": row["commit"]["message"].split("\n", 1)[0]}
        for row in commits
    ], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
