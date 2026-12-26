#!/usr/bin/env python3
"""Create only the single synthetic assignment index; never ingest real logs."""
import datetime
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
C = ["bash", str(ROOT / "scripts/docker-lab.sh"), "compose", "-p", "rikkei-ss17-bai01", "exec", "-T", "elasticsearch", "curl", "-fsS", "--max-time", "15"]
index = "rikkei-ss17-bai01-demo-logs"
base = "http://localhost:9200/" + index

def request(method, url, body=None):
    args = C + ["-X", method, url]
    if body is not None:
        args += ["-H", "Content-Type: application/json", "--data-binary", json.dumps(body)]
    print("$ " + subprocess.list2cmdline(args), flush=True)
    result = json.loads(subprocess.check_output(args, cwd=ROOT))
    print(json.dumps(result, indent=2), flush=True)
    return result

result = request("PUT", base, {"settings": {"number_of_shards": 1, "number_of_replicas": 0}, "mappings": {"properties": {"@timestamp": {"type": "date"}}}})
assert result["acknowledged"] is True
timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
doc = {"service": "rikkei-logging-demo", "level": "INFO", "message": "Elasticsearch and Kibana connectivity verified", "@timestamp": timestamp}
result = request("PUT", base + "/_doc/connectivity-proof?refresh=wait_for", doc)
assert result["result"] == "created"
result = request("GET", base + "/_doc/connectivity-proof")
assert result["found"] is True and result["_source"] == doc
result = request("GET", base + "/_count")
assert result["count"] == 1
request("GET", base + "/_search?pretty")
(ROOT / "docs/evidence/synthetic-document.json").write_text(json.dumps(doc, indent=2) + "\n")
print("Synthetic index creation / indexing / retrieval / count=1: PASS")
