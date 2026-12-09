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


def _inject_tv_bridge(www_dir: Path) -> None:
    bridge = Path("/home/alpesh/capacitor-ott-apps/capacitor-tv-bridge.js")
    idx = www_dir / "index.html"
    if bridge.exists() and idx.exists():
        shutil.copy2(bridge, www_dir / "capacitor-tv-bridge.js")
        html = idx.read_text(encoding="utf-8", errors="ignore")
        if "capacitor-tv-bridge.js" not in html and "</body>" in html:
            idx.write_text('<script src="capacitor-tv-bridge.js"></script>\n</body>'.join(html.rsplit("</body>", 1)), encoding="utf-8")


def _write_fullscreen_main_activity(android_dir: Path, package_name: str, is_tv: bool) -> None:
    pkg_path = android_dir / "app" / "src" / "main" / "java" / Path(*package_name.split("."))
    pkg_path.mkdir(parents=True, exist_ok=True)
    orient = "ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED" if is_tv else "ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE"
    (pkg_path / "MainActivity.java").write_text(f"""package {package_name};

import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.widget.FrameLayout;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebChromeClient;

public class MainActivity extends BridgeActivity {{
    private View customView;
    private WebChromeClient.CustomViewCallback customViewCallback;
    private FrameLayout fullscreenContainer;
    private int originalSystemUiVisibility;

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        WebView wv = getBridge().getWebView();
        if (wv != null) {{
            WebSettings ws = wv.getSettings();
            ws.setMediaPlaybackRequiresUserGesture(false);
            ws.setDomStorageEnabled(true);
            ws.setJavaScriptEnabled(true);
            ws.setSupportMultipleWindows(false);
            ws.setJavaScriptCanOpenWindowsAutomatically(false);
            wv.setFocusable(true);
            wv.setFocusableInTouchMode(true);
            wv.requestFocus();
            wv.setWebChromeClient(new BridgeWebChromeClient(getBridge()) {{
                @Override
                public void onShowCustomView(View view, CustomViewCallback callback) {{
                    if (customView != null) onHideCustomView();
                    customView = view;
                    customViewCallback = callback;
                    ViewGroup decor = (ViewGroup) getWindow().getDecorView();
                    originalSystemUiVisibility = decor.getSystemUiVisibility();
                    fullscreenContainer = new FrameLayout(MainActivity.this);
                    fullscreenContainer.setBackgroundColor(Color.BLACK);
                    fullscreenContainer.setFocusable(true);
                    fullscreenContainer.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
                    decor.addView(fullscreenContainer, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
                    decor.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
                    setRequestedOrientation({orient});
                    fullscreenContainer.requestFocus();
                }}
                @Override
                public void onHideCustomView() {{
                    if (customView == null) return;
                    ViewGroup decor = (ViewGroup) getWindow().getDecorView();
                    if (fullscreenContainer != null) {{ decor.removeView(fullscreenContainer); fullscreenContainer = null; }}
                    decor.setSystemUiVisibility(originalSystemUiVisibility);
                    setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
                    if (customViewCallback != null) {{ customViewCallback.onCustomViewHidden(); customViewCallback = null; }}
                    customView = null;
                    WebView webView = getBridge().getWebView();
                    if (webView != null) webView.requestFocus();
                }}
            }});
        }}
    }}

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {{
        int code = event.getKeyCode();
        if (code == KeyEvent.KEYCODE_BACK && event.getAction() == KeyEvent.ACTION_UP) {{
            if (customView != null) {{
                WebView wv = getBridge().getWebView();
                if (wv != null && wv.getWebChromeClient() != null) wv.getWebChromeClient().onHideCustomView();
                return true;
            }}
            WebView wv = getBridge().getWebView();
            if (wv != null) {{
                wv.evaluateJavascript("(function(){{ return window.__capHandleBack ? window.__capHandleBack() : 'EXIT'; }})();", val -> {{
                    if (val == null || val.contains("EXIT")) runOnUiThread(() -> finish());
                }});
                return true;
            }}
        }}
        if (event.getAction() == KeyEvent.ACTION_DOWN && (code == 85 || code == 126 || code == 127 || code == 90 || code == 89)) {{
            WebView wv = getBridge().getWebView();
            if (wv != null) {{ wv.evaluateJavascript("window.__capMediaKey && window.__capMediaKey(" + code + ");", null); return true; }}
        }}
        return super.dispatchKeyEvent(event);
    }}
}}
""", encoding="utf-8")


def build_capacitor_apk(
    source_dir: Path,
    app_name: str,
    package_name: str,
    project_dir: Path,
    apk_output_path: Path,
    target: str = "android-tv",
    logo_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Builds a Capacitor APK (smartphone or android-tv) from APK-TV-Converter."""
    import os
    from PIL import Image, ImageDraw

    is_tv = target == "android-tv"
    java_home = "/home/alpesh/.local/jdk-21"
    android_home = "/home/alpesh/.local/android-sdk"
    node_bin = "/home/alpesh/.local/node/bin"
    shared_nm = Path("/home/alpesh/capacitor-ott-apps/node_modules")

    project_dir.mkdir(parents=True, exist_ok=True)
    nm_link = project_dir / "node_modules"
    if not nm_link.exists() and shared_nm.exists():
        os.symlink(shared_nm, nm_link)
    pkg = project_dir / "package.json"
    if not pkg.exists():
        pkg.write_text(json.dumps({"name": "cap-app", "version": "1.0.0", "private": True}), encoding="utf-8")

    www_dir = project_dir / "www"
    if www_dir.exists():
        shutil.rmtree(www_dir)
    shutil.copytree(source_dir, www_dir)
    if logo_path and logo_path.exists():
        shutil.copy2(logo_path, www_dir / "logo.png")
    _inject_tv_bridge(www_dir)

    cap_cfg = {
        "appId": package_name,
        "appName": app_name,
        "webDir": "www",
        "server": {"androidScheme": "https"},
        "android": {"allowMixedContent": True},
        "tvMode": is_tv,
    }
    (project_dir / "capacitor.config.json").write_text(json.dumps(cap_cfg, indent=2), encoding="utf-8")

    env = os.environ.copy()
    env["PATH"] = f"{node_bin}:{java_home}/bin:{android_home}/platform-tools:{env.get('PATH', '')}"
    env["JAVA_HOME"] = java_home
    env["ANDROID_HOME"] = android_home
    env["ANDROID_SDK_ROOT"] = android_home

    android_dir = project_dir / "android"
    if not android_dir.exists():
        subprocess.run(["npx", "cap", "add", "android"], cwd=str(project_dir), env=env, check=True)
    subprocess.run(["npx", "cap", "sync", "android"], cwd=str(project_dir), env=env, check=True)
    _write_fullscreen_main_activity(android_dir, package_name, is_tv)

    res_dir = android_dir / "app" / "src" / "main" / "res"
    if logo_path and logo_path.exists():
        img = Image.open(logo_path).convert("RGBA")
        anydpi = res_dir / "mipmap-anydpi-v26"
        if anydpi.exists():
            shutil.rmtree(anydpi)
        for folder, size in {"mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96, "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192}.items():
            d = res_dir / folder
            d.mkdir(parents=True, exist_ok=True)
            c = Image.new("RGBA", (size, size), (15, 16, 20, 255))
            fg = img.copy()
            fg.thumbnail((int(size * 0.86), int(size * 0.86)), Image.Resampling.LANCZOS)
            c.paste(fg, ((size - fg.width) // 2, (size - fg.height) // 2), fg)
            c.save(d / "ic_launcher.png", "PNG")
            c.save(d / "ic_launcher_round.png", "PNG")
        if is_tv:
            dr = res_dir / "drawable"
            dr.mkdir(parents=True, exist_ok=True)
            b = Image.new("RGBA", (320, 180), (15, 16, 20, 255))
            ImageDraw.Draw(b).rectangle([0, 0, 320, 180], fill=(15, 16, 20, 255))
            fg = img.copy()
            fg.thumbnail((140, 140), Image.Resampling.LANCZOS)
            b.paste(fg, ((320 - fg.width) // 2, (180 - fg.height) // 2), fg)
            b.save(dr / "tv_banner.png", "PNG")

    mp = android_dir / "app" / "src" / "main" / "AndroidManifest.xml"
    if mp.exists():
        mt = mp.read_text(encoding="utf-8")
        if "android:usesCleartextTraffic" not in mt:
            mt = mt.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)
        if is_tv:
            if "android:banner=" not in mt:
                mt = mt.replace("<application", '<application\n        android:banner="@drawable/tv_banner"', 1)
            if "android.software.leanback" not in mt:
                mt = mt.replace("<application", '<uses-feature android:name="android.software.leanback" android:required="false" />\n    <application', 1)
            if "LEANBACK_LAUNCHER" not in mt:
                mt = mt.replace('<category android:name="android.intent.category.LAUNCHER" />', '<category android:name="android.intent.category.LAUNCHER" />\n                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />')
        mp.write_text(mt, encoding="utf-8")

    gp = android_dir / "gradle.properties"
    if gp.exists():
        gp.write_text(gp.read_text(encoding="utf-8").replace("-Xmx1536m", "-Xmx768m -XX:MaxMetaspaceSize=320m"), encoding="utf-8")

    subprocess.run(["./gradlew", ":app:assembleDebug", "--max-workers=1"], cwd=str(android_dir), env=env, check=True)
    built = android_dir / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
    apk_output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built, apk_output_path)
    return {"status": "success", "apk_path": str(apk_output_path), "target": target, "size": apk_output_path.stat().st_size}
