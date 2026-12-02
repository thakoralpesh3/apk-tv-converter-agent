import sys
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.adb_verifier import install_and_verify_tv_apk
from core.apk_engine import APKEngine


def test_extract_base_from_bundle(tmp_path):
    bundle = tmp_path / "app.apks"
    with zipfile.ZipFile(bundle, "w") as zf:
        zf.writestr("base.apk", b"BASEAPKDATA")
        zf.writestr("split_config.arm64_v8a.apk", b"SPLIT")
    engine = APKEngine()
    out = engine.extract_base_from_bundle(bundle, tmp_path / "out")
    assert out.name == "base.apk"
    assert out.read_bytes() == b"BASEAPKDATA"


def test_install_and_verify_tv_apk(tmp_path):
    apk = tmp_path / "tv.apk"
    apk.write_bytes(b"APK")
    with patch("core.adb_verifier.shutil.which", return_value="/usr/bin/adb"), \
         patch("core.adb_verifier.subprocess.run", side_effect=[
             MagicMock(returncode=0, stdout="Success", stderr=""),
             MagicMock(returncode=0, stdout="com.example.tv/.TvActivity", stderr=""),
         ]):
        res = install_and_verify_tv_apk(apk, package_name="com.example.tv")
    assert res["status"] == "success"
    assert res["leanback_verified"] is True
