import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_capacitor_tv_and_ree_bridges(tmp_path):
    from core.capacitor_tv_bridge import scaffold_capacitor_tv
    from core.reverse_engineer_everything_bridge import analyze_artifact

    out = tmp_path / "cap_tv"
    res = scaffold_capacitor_tv("MyTV", "com.example.tv", out)
    assert res["status"] == "success"
    assert "LEANBACK_LAUNCHER" in (out / "android" / "app" / "src" / "main" / "AndroidManifest.xml").read_text()

    html = tmp_path / "index.html"
    html.write_text("<script>function initTV(){}</script>")
    ree = analyze_artifact(target_path=html, output_dir=tmp_path / "ree")
    assert ree["status"] == "success"
    assert "initTV" in ree["discovered_functions"]


def test_fullscreen_main_activity_and_tv_bridge(tmp_path):
    from core.capacitor_tv_bridge import _inject_tv_bridge, _write_fullscreen_main_activity

    www = tmp_path / "www"
    www.mkdir()
    (www / "index.html").write_text("<html><body></body></html>")
    _inject_tv_bridge(www)
    assert "capacitor-tv-bridge.js" in (www / "index.html").read_text()

    android = tmp_path / "android"
    _write_fullscreen_main_activity(android, "com.test.tv", True)
    java = (android / "app/src/main/java/com/test/tv/MainActivity.java").read_text()
    assert "onShowCustomView" in java and "dispatchKeyEvent" in java
