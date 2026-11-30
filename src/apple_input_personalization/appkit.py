"""Optional verification in a dedicated window; never post global keystrokes."""

import json
import os
import plistlib
import signal
import subprocess

from .native import resource


def probe(work, pinyin, target):
    app = work / "IMEProbe.app/Contents"
    executable = app / "MacOS/IMEProbe"
    executable.parent.mkdir(parents=True, exist_ok=True)
    cache = work / "swift-cache"
    subprocess.run(["swiftc", "-module-cache-path", str(cache),
                    str(resource("native/appkit-probe.swift")), "-o", str(executable)],
                   check=True, timeout=60)
    (app / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleIdentifier": "org.example.native-pinyin-probe", "CFBundleName": "IME Probe",
        "CFBundleExecutable": "IMEProbe", "CFBundlePackageType": "APPL",
        "LSUIElement": False, "NSPrincipalClass": "NSApplication"}))
    context = json.loads(subprocess.check_output([str(executable), "--capture-context"], text=True, timeout=5))
    result_path = work / "appkit-result.json"
    pid_path = work / "appkit-result.json.pid"
    result_path.unlink(missing_ok=True)
    pid_path.unlink(missing_ok=True)
    try:
        with (work / "appkit.stderr").open("w") as errors:
            subprocess.run(["open", "-W", "-n", str(app.parent), "--args", pinyin, target,
                            str(result_path), str(context["pid"]), context["input_source"]],
                           stdout=subprocess.PIPE, stderr=errors, text=True, timeout=20, check=True)
    except subprocess.TimeoutExpired:
        if pid_path.exists():
            try:
                os.kill(int(pid_path.read_text()), signal.SIGTERM)
            except ProcessLookupError:
                pass
        raise
    finally:
        pid_path.unlink(missing_ok=True)
    if not result_path.exists():
        raise RuntimeError("AppKit probe produced no result; inspect the external work directory")
    return json.loads(result_path.read_text())
