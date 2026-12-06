"""Craft Anything (github.com/storytold/craft-anything) integration for APK-TV-Converter."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_CRAFT_ANYTHING_REPO = Path.home() / "craft-anything"


def _find_craft_cli(craft_repo: Path) -> Optional[Path]:
    which = shutil.which("craft-anything-cli")
    if which:
        return Path(which)
    for candidate in (
        craft_repo / "target" / "release" / "craft-anything-cli",
        craft_repo / "target" / "debug" / "craft-anything-cli",
        Path.home() / ".local" / "bin" / "craft-anything-cli",
    ):
        if candidate.is_file():
            return candidate
    return None


def _read_craft_version(craft_repo: Path) -> str:
    cargo_toml = craft_repo / "Cargo.toml"
    if not cargo_toml.is_file():
        return "unknown"
    for line in cargo_toml.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.strip().startswith("version ="):
            return line.split("=", 1)[1].strip().strip('"')
    return "unknown"


def craft_apk_tv_blueprint(
    input_apk: Path,
    output_apk: Path,
    app_name: str,
    package_name: str,
    target_mode: str,
    re_report: Dict[str, Any],
    manifest_changes: List[str],
    output_dir: Path,
    base_stem: Optional[str] = None,
    craft_repo: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generates a Craft Anything clean-room blueprint and runs craft-anything-cli triage if compiled."""
    repo = craft_repo or DEFAULT_CRAFT_ANYTHING_REPO
    if not repo.exists():
        return {"status": "error", "error": f"craft-anything repo not found at {repo}"}

    output_dir.mkdir(parents=True, exist_ok=True)
    cli_bin = _find_craft_cli(repo)
    cli_output: Optional[Any] = None

    if cli_bin and input_apk.is_file():
        try:
            proc = subprocess.run(
                [str(cli_bin), "--json", "triage", str(input_apk)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    cli_output = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    cli_output = proc.stdout.strip()
        except Exception as exc:
            cli_output = {"warning": f"craft-anything-cli triage skipped: {exc}"}

    blueprint = {
        "source_repo": "https://github.com/storytold/craft-anything",
        "local_repo": str(repo),
        "craft_anything_version": _read_craft_version(repo),
        "target_type": f"smartphone-apk-to-{target_mode}-apk",
        "app_name": app_name,
        "package_name": package_name,
        "input_apk": str(input_apk),
        "output_apk": str(output_apk),
        "framework": re_report.get("framework", "unknown"),
        "native_libraries": re_report.get("native_libraries", []),
        "manifest_changes": manifest_changes,
        "cli_available": cli_bin is not None,
        "cli_path": str(cli_bin) if cli_bin else None,
        "cli_triage": cli_output,
        "recommended_commands": {
            "triage": f"craft-anything-cli --json triage {input_apk}",
            "rebuild": f"craft-anything-cli rebuild {input_apk}",
        },
    }

    stem = base_stem or input_apk.stem
    bp_path = output_dir / f"{stem}-craft-anything-blueprint.json"
    bp_path.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")

    return {
        "status": "success",
        "blueprint_path": str(bp_path),
        "cli_available": cli_bin is not None,
        "craft_repo": str(repo),
    }
