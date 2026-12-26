#!/usr/bin/env python3
"""Capture only our actual headed Kibana browser, never an agent window."""
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"]))
client, = [c for c in clients if c["class"] == "ss17-browser"]
address = client["address"]
for expression in [
    'hl.dispatch(hl.dsp.window.move({window="address:' + address + '",workspace="27"}))',
    'hl.dispatch(hl.dsp.focus({window="address:' + address + '"}))',
    'hl.dispatch(hl.dsp.window.fullscreen({mode="maximized",action="set"}))',
]:
    subprocess.run(["hyprctl", "eval", expression], check=True, capture_output=True)
time.sleep(1)
active = json.loads(subprocess.check_output(["hyprctl", "activewindow", "-j"]))
assert active["address"] == address and active["class"] == "ss17-browser"
x, y = active["at"]
w, h = active["size"]
path = ROOT / sys.argv[1]
subprocess.run(["grim", "-g", f"{x},{y} {w}x{h}", str(path)], check=True)
print("Captured actual browser:", path)
