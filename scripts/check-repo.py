"""Check Markdown file links and the bundled n8n workflow."""

import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(<?([^>\s)]+)>?(?:\s+\"[^\"]*\")?\)")


def check_markdown() -> None:
    files = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *ROOT.glob("docs/**/*.md"), *ROOT.glob("examples/**/*.md")]
    broken = []
    for file in files:
        source = re.sub(r"(?ms)^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", file.read_text(encoding="utf-8"))
        for href in LINK.findall(source):
            url = urlsplit(href)
            if url.scheme or url.netloc or not url.path:
                continue
            target = (file.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                broken.append(f"{file.relative_to(ROOT)} -> {href}")
    if broken:
        raise SystemExit("Broken local link(s):\n" + "\n".join(broken))
    print(f"Checked local links in {len(files)} Markdown files.")


def check_workflow() -> None:
    workflow = json.loads((ROOT / "examples/n8n/check-synthetic-record.json").read_text())
    names = {node["name"] for node in workflow["nodes"]}
    if workflow["active"] or not names or len(names) != len(workflow["nodes"]):
        raise SystemExit("The bundled workflow must be inactive and have unique node names.")
    if any(node.get("credentials") for node in workflow["nodes"]):
        raise SystemExit("Remove credential references from the bundled workflow.")
    for name, connection in workflow["connections"].items():
        targets = {link["node"] for branch in connection["main"] for link in branch}
        if name not in names or not targets <= names:
            raise SystemExit(f"Unknown node in connections from {name}")
    print("Checked the inactive n8n workflow and node connections.")


if __name__ == "__main__":
    check_markdown()
    check_workflow()
