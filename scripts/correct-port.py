#!/usr/bin/env python3
"""Apply the assignment's only connectivity correction, preserving identity evidence."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ["bash", str(ROOT / "scripts/docker-lab.sh")]
names = ["rikkei-ss17-bai01-elasticsearch", "rikkei-ss17-bai01-kibana"]
before = []
for name in names:
    row = json.loads(subprocess.check_output(D + ["inspect", name]))[0]
    before.append({"name": name, "id": row["Id"], "mounts": row["Mounts"], "elasticsearch_hosts": [v for v in row["Config"]["Env"] if v.startswith("ELASTICSEARCH_HOSTS=")]})
(ROOT / "docs/evidence/identities-before.json").write_text(json.dumps(before, indent=2) + "\n")
compose = ROOT / "docker-compose.yml"
original = compose.read_text()
assert original.count('ELASTICSEARCH_HOSTS: "http://elasticsearch:9300"') == 1
(ROOT / "docs/evidence/faulty-active-compose.yml").write_text(original)
corrected = original.replace('ELASTICSEARCH_HOSTS: "http://elasticsearch:9300"', 'ELASTICSEARCH_HOSTS: "http://elasticsearch:9200"')
compose.write_text(corrected)
print("Only connectivity correction: ELASTICSEARCH_HOSTS http://elasticsearch:9300 -> http://elasticsearch:9200")
print("Before correction:", json.dumps(before, indent=2))
subprocess.run(D + ["compose", "-p", "rikkei-ss17-bai01", "config", "-q"], check=True)
