"""The documentation stays a trustworthy map of the repository.

- tests/README.md lists every test.
- The main README links every document.
- Every link from one document to another file points to a file that exists.
"""

import ast
import re
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
SKIP = {".venv", "data", "node_modules", "htmlcov", "build", "dist", ".git"}
LINK = re.compile(r"\]\(([^)\s]+)\)")


def documents() -> list[Path]:
    """Every Markdown file in the repository, plus the HTML pages in docs/."""
    found = [*ROOT.rglob("*.md"), *(ROOT / "docs").rglob("*.html")]
    return sorted(
        path
        for path in found
        if not any(part in SKIP or part.endswith("_cache") for part in path.relative_to(ROOT).parts)
    )


def test_every_test_is_listed_in_the_readme() -> None:
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    missing = [
        f"{path.relative_to(HERE)}::{node.name}"
        for path in sorted(HERE.rglob("test_*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.startswith("test_")
        and f"`{node.name}`" not in readme
    ]
    assert not missing, "Add these tests to tests/README.md:\n" + "\n".join(missing)


def test_the_main_readme_links_every_document() -> None:
    readme = ROOT / "README.md"
    linked = {(ROOT / target).resolve() for target in LINK.findall(readme.read_text("utf-8"))}
    missing = [
        str(path.relative_to(ROOT))
        for path in documents()
        if path != readme and path.resolve() not in linked
    ]
    assert not missing, "Link these from the Documentation section of README.md:\n" + "\n".join(
        missing
    )


def test_links_between_documents_work() -> None:
    broken = []
    for document in documents():
        if document.suffix != ".md":
            continue
        for target in LINK.findall(document.read_text("utf-8")):
            path = target.split("#")[0]
            if not path or re.match(r"^[a-z]+:", path):  # an anchor, or a web or mail link
                continue
            if not (document.parent / path).exists():
                broken.append(f"{document.relative_to(ROOT)}: {target}")
    assert not broken, "These links point to files that don't exist:\n" + "\n".join(broken)
