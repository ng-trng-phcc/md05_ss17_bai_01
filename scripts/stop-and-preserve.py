#!/usr/bin/env python3
"""Stop this project's two services only; retain all data/images/networks."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
C = D + ["compose", "-p", "rikkei-ss17-bai01"]
names = ["rikkei-ss17-bai01-elasticsearch", "rikkei-ss17-bai01-kibana"]
states = [json.loads(subprocess.check_output(D + ["inspect", name]))[0] for name in names]
for row in states:
    assert row["Config"]["Labels"]["com.docker.compose.project"] == "rikkei-ss17-bai01"
pids = []
for name in names:
    for line in subprocess.check_output(D + ["top", name, "-eo", "pid,comm"], text=True).splitlines()[1:]:
        pids.append(int(line.split()[0]))
print("Assignment process PIDs before stop:", pids, flush=True)
subprocess.run(["free", "-b"], check=True)
subprocess.run(C + ["stop"], check=True)
subprocess.run(C + ["ps", "-a"], check=True)
for name in names:
    row = json.loads(subprocess.check_output(D + ["inspect", name]))[0]
    assert row["State"]["Running"] is False
    assert row["State"]["OOMKilled"] is False
    print(name, "State=" + row["State"]["Status"], "ExitCode=" + str(row["State"]["ExitCode"]), "Pid=" + str(row["State"]["Pid"]))
assert all(not pathlib.Path(f"/proc/{pid}").exists() for pid in pids)
print("All recorded assignment processes exited: PASS (runtime process RSS released)", flush=True)
subprocess.run(["free", "-b"], check=True)
subprocess.run(["free", "-h"], check=True)
volume = "rikkei-ss17-bai01_elasticsearch-data"
subprocess.run(D + ["volume", "inspect", "--format", "Name={{.Name}} Driver={{.Driver}} Labels={{json .Labels}}", volume], check=True)
for image in ["docker.elastic.co/elasticsearch/elasticsearch:7.17.0", "docker.elastic.co/kibana/kibana:7.17.0"]:
    subprocess.run(D + ["image", "inspect", "--format", "Image={{.RepoTags}} Digest={{.RepoDigests}}", image], check=True)
subprocess.run(D + ["network", "inspect", "--format", "Name={{.Name}} ID={{.Id}}", "rikkei-ss17-bai01_elastic-network"], check=True)
print("\nRead-only comparison of unrelated baseline containers:")
for old in json.loads((ROOT / "docs/evidence/baseline-containers.json").read_text()):
    p = subprocess.run(D + ["inspect", "--format", "ID={{.Id}} State={{.State.Status}} OOMKilled={{.State.OOMKilled}} StartedAt={{.State.StartedAt}}", old["ID"]], text=True, capture_output=True)
    print(old["Names"] + ":", p.stdout.strip() if p.returncode == 0 else "baseline ID no longer present (concurrent owner lifecycle; not modified by this script)")
subprocess.run(D + ["ps", "-a"], check=True)
subprocess.run(["ss", "-ltnp"], check=True)
print("No down/prune/remove-volume or unrelated mutating command executed.")
