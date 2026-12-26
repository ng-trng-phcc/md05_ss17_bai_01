#!/usr/bin/env python3
"""Read-only preflight; never prints credentials or full container environments."""
import json
import os
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
commands = [
    ["date", "--iso-8601=seconds"], ["cat", "/etc/os-release"], ["uname", "-srmo"],
    ["git", "--version"], ["gh", "--version"], ["gh", "api", "user", "--jq", ".login"],
    ["docker", "context", "ls"], D + ["version"], D + ["info"], D + ["compose", "version"],
    ["free", "-h"], ["free", "-b"], ["df", "-h", str(ROOT)], ["uptime"],
    D + ["ps", "--no-trunc"], D + ["stats", "--no-stream"], D + ["network", "ls"],
    D + ["volume", "ls"], ["ss", "-ltnp"], ["/usr/sbin/sysctl", "vm.max_map_count"],
    ["cat", "/proc/pressure/memory"], ["virsh", "-c", "qemu:///system", "list", "--all"],
    ["gh", "repo", "view", "ng-trng-phcc/md05_ss17_bai_01", "--json", "name,visibility,url,defaultBranchRef"],
]
for command in commands:
    print("\n$ " + subprocess.list2cmdline(command), flush=True)
    try:
        p = subprocess.run(command, capture_output=True, text=True, timeout=40)
        print(p.stdout + p.stderr, end="")
        print(f"EXIT={p.returncode}")
    except (OSError, subprocess.TimeoutExpired) as error:
        print(type(error).__name__, str(error))
baseline = []
for line in subprocess.check_output(D + ["ps", "-a", "--format", "json"]).decode().splitlines():
    row = json.loads(line)
    baseline.append({key: row[key] for key in ["ID", "Names", "Image", "Status"]})
(ROOT / "docs/evidence/baseline-containers.json").write_text(json.dumps(baseline, indent=2) + "\n")
