#!/usr/bin/env python3
"""Photograph a real Kitty window displaying unmodified saved execution output."""
import json
import os
import pathlib
import shlex
import subprocess
import sys
import time
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv) == 3 and sys.argv[1] == "--display":
    path = pathlib.Path(sys.argv[2])
    print("SS17 / Exercise 01 — Authentic recorded output\nSource: " + str(path.relative_to(ROOT)) + "\n", flush=True)
    print(path.read_text(), end="", flush=True)
    input("\n[End of recorded output — Enter to close]")
    sys.exit()
if len(sys.argv) != 3:
    sys.exit("Usage: capture-terminal.py SOURCE OUTPUT.png")
source = (ROOT / sys.argv[1]).resolve()
output = (ROOT / sys.argv[2]).resolve()
assert source.is_relative_to(ROOT) and output.is_relative_to(ROOT)
source.read_text()
window_class = "ss17-evidence-" + uuid.uuid4().hex[:8]
cmd = ["kitty", "--class", window_class, "--title", "SS17 Evidence", "-o", "font_size=11", "-o", "confirm_os_window_close=0", "python3", str(pathlib.Path(__file__).resolve()), "--display", str(source)]
subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
client = None
for _ in range(80):
    clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"]))
    found = [c for c in clients if c["class"] == window_class]
    if found:
        client = found[-1]
        break
    time.sleep(0.1)
if client is None:
    sys.exit("Kitty did not start")
address = client["address"]
try:
    subprocess.run(["hyprctl", "eval", 'hl.dispatch(hl.dsp.window.move({window="address:' + address + '",workspace="27"}))'], check=True, capture_output=True)
    subprocess.run(["hyprctl", "eval", 'hl.dispatch(hl.dsp.focus({window="address:' + address + '"}))'], check=True, capture_output=True)
    subprocess.run(["hyprctl", "eval", 'hl.dispatch(hl.dsp.window.fullscreen({mode="maximized",action="set"}))'], check=True, capture_output=True)
    time.sleep(1.5)
    # Abort instead of photographing other agents or unrelated applications.
    focused = json.loads(subprocess.check_output(["hyprctl", "activewindow", "-j"]))
    assert focused["address"] == address, "Another window took focus; no screenshot taken"
    x, y = focused["at"]
    w, h = focused["size"]
    subprocess.run(["grim", "-g", f"{x},{y} {w}x{h}", str(output)], check=True)
    print("Captured actual Kitty output:", output)
finally:
    subprocess.run(["hyprctl", "eval", 'hl.dispatch(hl.dsp.window.close({window="address:' + address + '"}))'], check=True, capture_output=True)
