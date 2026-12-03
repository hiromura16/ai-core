"""Validate and execute every committed notebook without persisting new outputs."""

from pathlib import Path

from nbclient import NotebookClient
import nbformat


NOTEBOOKS = Path(__file__).resolve().parents[1] / "notebooks"
for path in sorted(NOTEBOOKS.glob("*.ipynb")):
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    NotebookClient(notebook, timeout=90, resources={"metadata": {"path": str(NOTEBOOKS)}}).execute()
    print(f"Executed {path.name}")
