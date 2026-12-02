"""ADB Real-Device Install & Android TV Leanback Verification Helper."""

import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional


def install_and_verify_tv_apk(
    apk_path: Path,
    package_name: Optional[str] = None,
    device_serial: Optional[str] = None,
    timeout: int = 60,
) -> Dict[str, Any]:
    """Installs an APK over ADB and optionally verifies Leanback launchability."""
    if not apk_path.exists():
        return {"status": "error", "error": f"APK not found: {apk_path}"}
    adb = shutil.which("adb")
    if not adb:
        return {"status": "error", "error": "adb binary not found in PATH"}

    base = [adb] + (["-s", device_serial] if device_serial else [])
    install_res = subprocess.run(
        [*base, "install", "-r", "-t", str(apk_path)],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if install_res.returncode != 0:
        return {
            "status": "failed",
            "stage": "install",
            "stderr": install_res.stderr.strip(),
            "stdout": install_res.stdout.strip(),
        }

    leanback_verified = False
    if package_name:
        chk = subprocess.run(
            [*base, "shell", "cmd", "package", "resolve-activity", "--brief", "-c", "android.intent.category.LEANBACK_LAUNCHER", package_name],
            capture_output=True,
            text=True,
            timeout=15,
        )
        leanback_verified = chk.returncode == 0 and package_name in chk.stdout

    return {
        "status": "success",
        "apk": str(apk_path),
        "leanback_verified": leanback_verified,
    }
