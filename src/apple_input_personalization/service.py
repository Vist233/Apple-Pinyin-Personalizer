"""Prevent competing native input-method writers during an authorized replay."""

import os
import signal
import subprocess
import time
from contextlib import contextmanager

from .native import Engine
from .storage import backup_profile


def running_pids():
    result = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "SCIM_Extension"],
                            capture_output=True, text=True, timeout=5)
    if result.returncode not in (0, 1):
        raise RuntimeError("Cannot inspect the native input-method writer; stop before learning")
    return {int(value) for value in result.stdout.split()}


def stop_writer():
    original = running_pids()
    for pid in original:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    time.sleep(0.25)
    for pid in running_pids() & original:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 2
    while running_pids() and time.monotonic() < deadline:
        time.sleep(0.05)
    if running_pids():
        raise RuntimeError("Native input service restarted; exclusive learning is not established")


def assert_quiet():
    if running_pids():
        raise RuntimeError("Native input service became active during replay; stop")


@contextmanager
def exclusive_profile(work, allow_restart):
    if not allow_restart:
        if running_pids():
            raise RuntimeError("Native IME is running; use an authorized quiet period and --quiesce-input-method")
        yield
        return
    # This briefly selects an already-enabled Latin source, then restores the exact
    # previous source. It never adds an input method or changes security settings.
    with Engine(work, "source-control") as controller:
        previous = controller.request("source-info")["identifier"]
        backup_profile(work / "backups" / f"before-service-{time.time_ns()}")
        try:
            controller.request("source-select", {"identifier": "com.apple.keylayout.ABC"})
            if controller.request("source-info")["identifier"] != "com.apple.keylayout.ABC":
                raise RuntimeError("Could not establish the temporary Latin input source")
            stop_writer()
            yield
        finally:
            controller.request("source-select", {"identifier": previous})
            if controller.request("source-info")["identifier"] != previous:
                raise RuntimeError("Previous input source was not restored")
