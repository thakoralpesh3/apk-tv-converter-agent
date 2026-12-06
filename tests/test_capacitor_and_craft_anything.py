import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.capacitor_tv_bridge import patch_decoded_capacitor_for_tv, scaffold_capacitor_tv
from core.craft_anything_bridge import craft_apk_tv_blueprint


def test_patch_decoded_capacitor_for_tv(tmp_path):
    decoded = tmp_path / "decoded"
    cap_cfg = decoded / "assets" / "public" / "capacitor.config.json"
    cap_cfg.parent.mkdir(parents=True)
    cap_cfg.write_text(json.dumps({"appId": "com.example.tv", "appName": "TVApp"}), encoding="utf-8")

    res = patch_decoded_capacitor_for_tv(decoded)
    assert res["detected"] is True
    updated = json.loads(cap_cfg.read_text(encoding="utf-8"))
    assert updated["tvMode"] is True
    assert updated["dpadNavigation"] is True
    assert updated["android"]["allowMixedContent"] is True


def test_scaffold_capacitor_tv(tmp_path):
    decoded = tmp_path / "decoded"
    (decoded / "assets" / "public").mkdir(parents=True)
    (decoded / "assets" / "public" / "index.html").write_text("<h1>TV</h1>", encoding="utf-8")
    out = tmp_path / "cap_tv"

    res = scaffold_capacitor_tv("TVApp", "com.example.tv", out, decoded_dir=decoded)
    assert res["status"] == "success"
    assert (out / "capacitor.config.json").is_file()
    assert (out / "www" / "index.html").is_file()
    manifest = (out / "android" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert "LEANBACK_LAUNCHER" in manifest
    assert "android.software.leanback" in manifest


def test_craft_apk_tv_blueprint(tmp_path):
    in_apk = tmp_path / "app-smartphone.apk"
    out_apk = tmp_path / "app-converted-tv.apk"
    in_apk.write_bytes(b"PK\x03\x04")
    out_apk.write_bytes(b"PK\x03\x04")
    out_dir = tmp_path / "out"

    res = craft_apk_tv_blueprint(
        input_apk=in_apk,
        output_apk=out_apk,
        app_name="MyApp",
        package_name="com.example.myapp",
        target_mode="tv",
        re_report={"framework": "Cordova / Capacitor (Hybrid Web)", "native_libraries": []},
        manifest_changes=["Added LEANBACK_LAUNCHER"],
        output_dir=out_dir,
        base_stem="MyApp",
    )
    assert res["status"] == "success"
    bp = json.loads(Path(res["blueprint_path"]).read_text(encoding="utf-8"))
    assert bp["source_repo"] == "https://github.com/storytold/craft-anything"
    assert bp["target_type"] == "smartphone-apk-to-tv-apk"
    assert bp["package_name"] == "com.example.myapp"
