#!/usr/bin/env python3
"""Create an annotated tag/release, then verify all assets are public and exact."""
import json
import pathlib
import subprocess
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = "ng-trng-phcc/md05_ss17_bai_01"
TAG = "ss17-bai-01"

def run(args):
    print("$ " + subprocess.list2cmdline(args), flush=True)
    subprocess.run(args, cwd=ROOT, check=True)

run(["git", "fetch", "origin", "main"])
head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
remote = subprocess.check_output(["git", "rev-parse", "origin/main"], cwd=ROOT, text=True).strip()
assert head == remote, "Local/remote main mismatch before release"
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip(), "Commit all submission documentation before release"
api = json.loads(subprocess.check_output(["gh", "api", "repos/" + REPO], cwd=ROOT, text=True))
assert api["private"] is False and api["default_branch"] == "main"
print("Public repo / main / SHA:", head)
probe = subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/tags/" + TAG], cwd=ROOT, text=True, capture_output=True)
if probe.returncode:
    run(["git", "tag", "-a", TAG, "-m", "Session 17 - Exercise 01 - Elasticsearch and Kibana Connectivity"])
else:
    target = subprocess.check_output(["git", "rev-parse", TAG + "^{commit}"], cwd=ROOT, text=True).strip()
    assert target == head, "Refusing to move an existing release tag"
run(["git", "push", "origin", TAG])

hw = ROOT / "homework/session_17/exercise_01"
assets = [hw / f"{i:02d}_{name}.png" for i, name in enumerate([
    "incorrect_elasticsearch_port", "elastic_stack_containers", "elasticsearch_http_api",
    "kibana_not_ready", "kibana_connection_error_logs", "corrected_elasticsearch_hosts",
    "kibana_recreated", "kibana_status_healthy", "kibana_interface_working",
    "elasticsearch_query_from_kibana", "elastic_stack_resource_usage", "elastic_stack_verification"], 1)]
assets += [hw / "linux_commands.txt", ROOT / "docker-compose.yml", ROOT / "docs/research-notes.md",
           ROOT / "docs/troubleshooting-report.md", ROOT / "docs/verification-results.md", ROOT / "docs/resource-assessment.md"]
assert len(assets) == 18 and all(p.is_file() and p.stat().st_size for p in assets)
notes = f"""## Kết quả thực tế

- Elasticsearch **7.17.0**, Kibana **7.17.0**, official linux/amd64 images.
- Lỗi ban đầu `http://elasticsearch:9300`: Kibana thật ghi `Unable to retrieve version information from Elasticsearch nodes. Parse Error: Expected HTTP/`; browser/API 503 server-not-ready.
- Sửa thành `http://elasticsearch:9200` (Elasticsearch HTTP REST; port 9300 là transport).
- Elasticsearch health **green**, 1 node.
- Kibana recreate riêng thành công; Elasticsearch container ID/data volume giữ nguyên.
- Kibana API HTTP 200, status 7.17.0 **green**, Elasticsearch available; saved-object migrations hoàn thành.
- Browser Home/Dev Tools sử dụng được. Dev Tools query trả HTTP 200, **1 synthetic document**.
- Sample sau readiness: Elasticsearch process RSS **1014.89 MiB**, Kibana **512.23 MiB**, tổng **1527.12 MiB**. Daemon rootless thiếu memory accounting; 0B từ docker stats không phải usage; RSS chỉ là proxy. MemAvailable ~**5.51 GiB** lúc sample.
- Final commit SHA: `{head}` (`ng.trgg.phcc <phuockt04062005@gmail.com>`).
- Stack đã stop; giữ images/network/data volume và synthetic data.
- Historical 7.17.0, security disabled và loopback-only; education lab only, không production.
"""
existing = subprocess.run(["gh", "release", "view", TAG, "--json", "url,tagName,assets"], cwd=ROOT, text=True, capture_output=True)
if existing.returncode:
    notes_file = ROOT / ".runtime/release-notes.md"
    notes_file.parent.mkdir(exist_ok=True)
    notes_file.write_text(notes)
    run(["gh", "release", "create", TAG, "--verify-tag", "--title", "Session 17 - Exercise 01 - Elasticsearch and Kibana Connectivity", "--notes-file", str(notes_file), *map(str, assets)])
else:
    release_old = json.loads(existing.stdout)
    assert {a["name"] for a in release_old["assets"]} == {p.name for p in assets}, "Existing release assets differ; refusing overwrite/removal"

release = json.loads(subprocess.check_output(["gh", "release", "view", TAG, "--json", "url,tagName,assets"], cwd=ROOT, text=True))
assert release["tagName"] == TAG and len(release["assets"]) == 18
expected = {p.name: p.stat().st_size for p in assets}
actual = {a["name"]: a["size"] for a in release["assets"]}
assert actual == expected, "Remote asset names/sizes differ"
target = subprocess.check_output(["gh", "api", f"repos/{REPO}/commits/{TAG}", "--jq", ".sha"], cwd=ROOT, text=True).strip()
assert target == head
for item in release["assets"]:
    with urllib.request.urlopen(urllib.request.Request(item["browser_download_url"], method="HEAD"), timeout=30) as response:
        assert response.status == 200, item["name"]
    print("Remote public asset PASS:", item["name"], item["size"], "bytes")
print("Release URL:", release["url"])
print("Remote tag SHA:", target)
print("Remote public assets verified: 18/18, names and byte sizes match")
