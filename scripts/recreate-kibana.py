#!/usr/bin/env python3
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
before = json.loads((ROOT / "docs/evidence/identities-before.json").read_text())
subprocess.run(D + ["compose", "-p", "rikkei-ss17-bai01", "up", "-d", "--no-deps", "--force-recreate", "kibana"], check=True)
after = []
for old in before:
    row = json.loads(subprocess.check_output(D + ["inspect", old["name"]]))[0]
    after.append({"name": old["name"], "id": row["Id"], "mounts": row["Mounts"], "elasticsearch_hosts": [v for v in row["Config"]["Env"] if v.startswith("ELASTICSEARCH_HOSTS=")]})
assert before[0]["id"] == after[0]["id"]
assert before[0]["mounts"] == after[0]["mounts"]
assert before[1]["id"] != after[1]["id"]
assert after[1]["elasticsearch_hosts"] == ["ELASTICSEARCH_HOSTS=http://elasticsearch:9200"]
(ROOT / "docs/evidence/identities-after.json").write_text(json.dumps(after, indent=2) + "\n")
for old, new in zip(before, after):
    print(old["name"] + ":\n  BEFORE " + old["id"] + "\n  AFTER  " + new["id"])
print("Elasticsearch ID unchanged: PASS; data volume unchanged: PASS")
print("Kibana ID changed: PASS; effective " + after[1]["elasticsearch_hosts"][0])
