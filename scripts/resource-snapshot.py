#!/usr/bin/env python3
"""RSS fallback when rootless Docker has no delegated memory controller."""
import datetime
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
print("UTC:", datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
names = ["rikkei-ss17-bai01-elasticsearch", "rikkei-ss17-bai01-kibana"]
subprocess.run(D + ["stats", "--no-stream"] + names, check=True)
print("\nNOTE: Docker cgroup memory controller unavailable; 0B is NOT real memory usage.")
combined = 0
for name in names:
    state = json.loads(subprocess.check_output(D + ["inspect", "--format", "{{json .State}}", name]))
    print(name, "state:", json.dumps(state))
    text = subprocess.check_output(D + ["top", name, "-eo", "pid,ppid,rss,pcpu,comm"], text=True)
    print(text, end="")
    rss = sum(int(line.split()[2]) for line in text.splitlines()[1:])
    combined += rss
    print(f"Process RSS sum: {rss} KiB = {rss / 1024:.2f} MiB (not cgroup working set)")
print(f"Combined process RSS sum: {combined} KiB = {combined / 1024:.2f} MiB", flush=True)
subprocess.run(["free", "-h"], check=True)
subprocess.run(["free", "-b"], check=True)
subprocess.run(["uptime"], check=True)
print(pathlib.Path('/proc/pressure/memory').read_text())
