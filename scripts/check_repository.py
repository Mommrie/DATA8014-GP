"""Read-only project file/link/notebook checks using the standard library."""
import ast
import json
from pathlib import Path
import re

from build_notebook import build
from build_multiround_notebook import build_multi
from build_study_notebook import build_study


ROOT = Path(__file__).resolve().parents[1]
IGNORE = {".git", ".runtime", ".venv", ".tools", ".cache", "__pycache__", "outputs"}


def check():
    count = 0
    errors = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or any(part in IGNORE for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix not in (".py", ".md", ".json", ".ipynb", ".txt"):
            continue
        count += 1
        name = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
            scan_text = text
            if path.suffix == ".ipynb":
                notebook_value = json.loads(text)
                scan_text = "\n".join(line for cell in notebook_value["cells"]
                                      for line in "".join(cell["source"]).splitlines()
                                      if not line.startswith("PAYLOAD = "))
            if re.search(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", scan_text):
                raise ValueError("Possible embedded credential")
            if re.search(r"[A-Z]:[\\/]", scan_text):
                raise ValueError("Absolute workstation path")
            if path.suffix == ".py":
                ast.parse(text)
            if path.suffix in (".json", ".ipynb"):
                value = json.loads(text)
                if path.suffix == ".ipynb":
                    for cell in value["cells"]:
                        if cell["cell_type"] == "code":
                            ast.parse("".join(cell["source"]))
            if path.suffix == ".md":
                for link in re.findall(r"\]\(([^)]+)\)", text):
                    if "://" in link or link.startswith("#"):
                        continue
                    target = (path.parent / link.split("#")[0]).resolve()
                    target.relative_to(ROOT)
                    if not target.exists():
                        raise ValueError("Missing local link: " + link)
        except (ValueError, SyntaxError, KeyError) as error:
            errors.append(name + ": " + str(error))
    notebook = ROOT / "notebooks/quickstart.zh-CN.ipynb"
    if not notebook.exists() or json.loads(notebook.read_text(encoding="utf-8")) != build():
        errors.append("Notebook snapshot differs from source")
    multi = ROOT / 'notebooks/multiround.zh-CN.ipynb'
    if not multi.exists() or json.loads(multi.read_text(encoding='utf-8')) != build_multi():
        errors.append('Multi-round notebook snapshot differs from source')
    study = ROOT / 'notebooks/study.zh-CN.ipynb'
    if not study.exists() or json.loads(study.read_text(encoding='utf-8')) != build_study():
        errors.append('Study notebook snapshot differs from source')
    result = {"checked_files": count, "errors": errors}
    print(json.dumps(result, indent=2))
    return not errors


if __name__ == "__main__":
    raise SystemExit(0 if check() else 1)
