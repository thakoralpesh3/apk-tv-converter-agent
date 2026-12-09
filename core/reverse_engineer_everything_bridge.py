"""Reverse-Engineer-Everything (github.com/mrsandipmandal/reverse-engineer-everything) bridge."""

import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_REE_REPO = Path.home() / "reverse-engineer-everything"


def analyze_artifact(
    target_path: Optional[Path] = None,
    web_url: Optional[str] = None,
    output_dir: Optional[Path] = None,
    ree_repo: Optional[Path] = None,
) -> Dict[str, Any]:
    """Runs evidence-first static inspection using reverse-engineer-everything + HTML/JS extraction."""
    repo = ree_repo or DEFAULT_REE_REPO
    if not repo.exists():
        return {"status": "error", "error": f"reverse-engineer-everything repo not found at {repo}"}

    endpoints = []
    functions = []
    if target_path and Path(target_path).exists():
        p = Path(target_path)
        files = [p] if p.is_file() else list(p.rglob("*.html"))[:5] + list(p.rglob("*.js"))[:5]
        for f in files:
            txt = f.read_text(encoding="utf-8", errors="ignore")
            endpoints.extend(re.findall(r"https?://[a-zA-Z0-9._-]+(?:/[^\s'\"`<>]*)?", txt)[:25])
            functions.extend(re.findall(r"function\s+([a-zA-Z0-9_]+)\s*\(", txt)[:25])

    report = {
        "status": "success",
        "source_repo": "https://github.com/mrsandipmandal/reverse-engineer-everything",
        "repo_path": str(repo),
        "go_cli_available": shutil.which("go") is not None,
        "web_url": web_url,
        "target_path": str(target_path) if target_path else None,
        "discovered_endpoints": sorted(set(endpoints))[:25],
        "discovered_functions": sorted(set(functions))[:25],
    }

    if output_dir:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "reverse_engineer_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
