#!/usr/bin/env python3
"""Bounded application readiness check, not just HTTP liveness."""
import json
import http.client
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
C = D + ["compose", "-p", "rikkei-ss17-bai01"]
mapping = subprocess.check_output(C + ["port", "kibana", "5601"], text=True).strip()
assert mapping.startswith("127.0.0.1:")
for attempt in range(1, 61):
    mem = dict(line.split(":", 1) for line in pathlib.Path("/proc/meminfo").read_text().splitlines())
    available = int(mem["MemAvailable"].split()[0])
    if available < 1536 * 1024:
        print("Resource safety gate: stopping ONLY assignment stack", flush=True)
        subprocess.run(C + ["stop"], check=True)
        sys.exit(2)
    try:
        with urllib.request.urlopen("http://" + mapping + "/api/status", timeout=5) as response:
            data = json.load(response)
        overall = data["status"]["overall"]
        print(f"Attempt {attempt}: HTTP 200, version={data['version']['number']}, overall={overall}", flush=True)
        if data["version"]["number"] == "7.17.0" and (overall.get("level") == "available" or overall.get("state") == "green"):
            (ROOT / "docs/evidence/kibana-status.json").write_text(json.dumps(data, indent=2) + "\n")
            print("Kibana readiness: PASS", flush=True)
            sys.exit()
    except (urllib.error.URLError, OSError, http.client.HTTPException, KeyError, json.JSONDecodeError) as error:
        print(f"Attempt {attempt}: {error}; MemAvailable={available} KiB", flush=True)
    time.sleep(3)
sys.exit("Kibana did not become ready within bounded ~8-minute maximum")
