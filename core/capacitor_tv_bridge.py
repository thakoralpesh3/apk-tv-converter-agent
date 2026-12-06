"""Capacitor Android TV integration for APK-TV-Converter using local /home/alpesh/capacitor templates."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


DEFAULT_CAPACITOR_REPO = Path.home() / "capacitor"


def patch_decoded_capacitor_for_tv(decoded_dir: Path) -> Dict[str, Any]:
    """Patches capacitor.config.json inside a decoded APK for Android TV compatibility."""
    patched = []
    for rel in ("assets/public/capacitor.config.json", "assets/capacitor.config.json"):
        cfg_path = decoded_dir / rel
        if cfg_path.is_file():
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            except Exception:
                cfg = {}
            android_cfg = cfg.setdefault("android", {})
            android_cfg.setdefault("allowMixedContent", True)
            cfg["tvMode"] = True
            cfg["dpadNavigation"] = True
            cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            patched.append(str(cfg_path))
    return {"detected": bool(patched), "patched_files": patched}


def scaffold_capacitor_tv(
    app_name: str,
    package_name: str,
    output_dir: Path,
    decoded_dir: Optional[Path] = None,
    capacitor_repo: Optional[Path] = None,
) -> Dict[str, Any]:
    """Scaffolds a Capacitor Android TV project from capacitor/android-template."""
    cap_repo = capacitor_repo or DEFAULT_CAPACITOR_REPO
    template_dir = cap_repo / "android-template"
    if not template_dir.exists():
        return {"status": "error", "error": f"Capacitor android-template not found at {template_dir}"}

    output_dir.mkdir(parents=True, exist_ok=True)
    config: Dict[str, Any] = {
        "appId": package_name,
        "appName": app_name,
        "webDir": "www",
        "android": {"allowMixedContent": True},
        "tvMode": True,
    }
    (output_dir / "capacitor.config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")

    pkg_json = {
        "name": package_name.replace(".", "-").lower(),
        "version": "1.0.0",
        "private": True,
        "dependencies": {"@capacitor/core": "^7.0.0", "@capacitor/android": "^7.0.0"},
    }
    (output_dir / "package.json").write_text(json.dumps(pkg_json, indent=2), encoding="utf-8")

    www_dir = output_dir / "www"
    www_dir.mkdir(parents=True, exist_ok=True)
    if decoded_dir:
        decoded_public = decoded_dir / "assets" / "public"
        if decoded_public.is_dir():
            shutil.copytree(decoded_public, www_dir, dirs_exist_ok=True)

    android_dir = output_dir / "android"
    shutil.copytree(template_dir, android_dir, dirs_exist_ok=True)

    public_assets = android_dir / "app" / "src" / "main" / "assets" / "public"
    public_assets.mkdir(parents=True, exist_ok=True)
    if www_dir.exists():
        shutil.copytree(www_dir, public_assets, dirs_exist_ok=True)

    manifest_path = android_dir / "app" / "src" / "main" / "AndroidManifest.xml"
    if manifest_path.is_file():
        manifest_text = manifest_path.read_text(encoding="utf-8", errors="ignore")
        if "android.software.leanback" not in manifest_text:
            manifest_text = manifest_text.replace(
                "<application",
                '<uses-feature android:name="android.software.leanback" android:required="false" />\n    <application',
                1,
            )
        if "LEANBACK_LAUNCHER" not in manifest_text:
            manifest_text = manifest_text.replace(
                '<category android:name="android.intent.category.LAUNCHER" />',
                '<category android:name="android.intent.category.LAUNCHER" />\n                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />',
            )
        manifest_path.write_text(manifest_text, encoding="utf-8")

    synced = False
    npx = shutil.which("npx")
    if npx:
        res = subprocess.run([npx, "cap", "sync", "android"], cwd=str(output_dir), capture_output=True, text=True)
        synced = res.returncode == 0

    return {
        "status": "success",
        "project_dir": str(output_dir),
        "android_dir": str(android_dir),
        "cap_synced": synced,
    }
