"""A bounded JSON-lines client for the local Apple engine process."""

import json
import os
import platform
import selectors
import subprocess
import sysconfig
import time
from pathlib import Path

from .storage import REPOSITORY, checksum


def resource(relative):
    checkout = REPOSITORY / relative
    installed = Path(sysconfig.get_path("data")) / "share/apple-input-personalization" / relative
    for path in (checkout, installed):
        if path.is_file():
            return path
    raise FileNotFoundError(f"Missing packaged resource: {relative}")


def build(work):
    if platform.system() != "Darwin":
        raise RuntimeError("The native engine requires macOS")
    source = resource("native/engine.m")
    directory = work / "build"
    directory.mkdir(exist_ok=True)
    binary = directory / "engine"
    stamp = directory / "source.sha256"
    if binary.exists() and stamp.exists() and stamp.read_text() == checksum(source):
        return binary
    subprocess.run(["clang", "-O2", "-Wall", "-Wextra", "-Werror", "-fobjc-arc",
                    "-framework", "Foundation", "-framework", "Carbon", f"-ffile-prefix-map={REPOSITORY}=.",
                    str(source), "-o", str(binary)], check=True, timeout=60)
    stamp.write_text(checksum(source))
    return binary


class Engine:
    def __init__(self, work, label="engine"):
        binary = build(work)
        self.stderr = (work / f"{label}.stderr").open("wb")
        try:
            self.process = subprocess.Popen([str(binary)], stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=self.stderr)
        except Exception:
            self.stderr.close()
            raise
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        self.buffer = b""

    def request(self, operation, sample=None):
        request = {"op": operation}
        if sample:
            request.update({name: sample[name] for name in ("pinyin", "target", "context", "identifier") if name in sample})
        self.process.stdin.write(json.dumps(request, ensure_ascii=False).encode() + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + 30
        while b"\n" not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not self.selector.select(remaining):
                raise TimeoutError("Native engine response exceeded 30 seconds")
            block = os.read(self.process.stdout.fileno(), 65536)
            if not block:
                raise RuntimeError("Native engine exited before returning a response")
            self.buffer += block
            if len(self.buffer) > 1024 * 1024:
                raise RuntimeError("Native response exceeded the protocol size limit")
        line, self.buffer = self.buffer.split(b"\n", 1)
        response = json.loads(line)
        if response.get("error") and response["error"] != "target_not_selectable":
            raise RuntimeError(f"Native engine rejected the request: {response['error']}")
        return response

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        self.selector.close()
        self.process.stdout.close()
        if not self.process.stdin.closed:
            self.process.stdin.close()
        self.stderr.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
