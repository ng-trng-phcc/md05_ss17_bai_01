#!/usr/bin/env bash
# Read-only verification of this assignment, not other projects.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
D=(bash scripts/docker-lab.sh)
C=("${D[@]}" compose -p rikkei-ss17-bai01)
trap 'rc=$?; if ((rc)); then echo "Overall verification: FAIL (line $LINENO, exit $rc)" >&2; fi' EXIT
for binary in docker curl jq; do command -v "$binary" >/dev/null; done
"${C[@]}" config -q
echo 'Docker Compose configuration: PASS'
config=$("${C[@]}" config --format json)
jq -e '.name == "rikkei-ss17-bai01" and (.services | keys == ["elasticsearch", "kibana"]) and .services.elasticsearch.image == "docker.elastic.co/elasticsearch/elasticsearch:7.17.0" and .services.kibana.image == "docker.elastic.co/kibana/kibana:7.17.0" and .services.kibana.environment.ELASTICSEARCH_HOSTS == "http://elasticsearch:9200" and ((.services.elasticsearch.ports // []) | length == 0) and (.services.kibana.ports | length == 1 and .[0].host_ip == "127.0.0.1" and .[0].target == 5601)' <<<"$config" >/dev/null
for service in elasticsearch kibana; do
  cid=$("${C[@]}" ps -q "$service")
  [[ -n "$cid" ]]
  details=$("${D[@]}" inspect "$cid")
  jq -e --arg service "$service" '.[0] | .State.Running == true and .State.OOMKilled == false and .Config.Labels["com.docker.compose.project"] == "rikkei-ss17-bai01" and .Config.Labels["com.docker.compose.service"] == $service and (.HostConfig.Privileged == false) and (.NetworkSettings.Networks | keys == ["rikkei-ss17-bai01_elastic-network"])' <<<"$details" >/dev/null
  echo "$service container state / isolation: PASS"
done
es=$("${C[@]}" exec -T elasticsearch curl -fsS --max-time 10 http://localhost:9200/)
jq -e '.version.number == "7.17.0"' <<<"$es" >/dev/null
echo 'Elasticsearch HTTP API / version 7.17.0: PASS'
health=$("${C[@]}" exec -T elasticsearch curl -fsS --max-time 15 'http://localhost:9200/_cluster/health?wait_for_status=yellow&timeout=10s')
jq -e '(.status == "green" or .status == "yellow") and .number_of_nodes == 1 and .timed_out == false' <<<"$health" >/dev/null
echo "Elasticsearch cluster health: PASS ($(jq -r .status <<<"$health"))"
kibana=$("${C[@]}" ps -q kibana)
"${D[@]}" inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$kibana" | grep -Fxq 'ELASTICSEARCH_HOSTS=http://elasticsearch:9200'
echo 'Kibana Elasticsearch URL: PASS'
"${C[@]}" exec -T kibana /usr/share/kibana/node/bin/node -e 'require("dns").lookup("elasticsearch",(e,a)=>{if(e){console.error(e);process.exit(1)}console.log("Elasticsearch service DNS: PASS ("+a+")")})'
"${C[@]}" exec -T kibana /usr/share/kibana/node/bin/node -e 'const r=require("http").get("http://elasticsearch:9200/",res=>{let b="";res.on("data",d=>b+=d);res.on("end",()=>{if(res.statusCode!==200||JSON.parse(b).version.number!=="7.17.0")process.exit(1);console.log("Internal Elasticsearch HTTP connectivity: PASS")})});r.setTimeout(8000,()=>r.destroy(new Error("timeout")));r.on("error",e=>{console.error(e.message);process.exit(1)})'
mapping=$("${C[@]}" port kibana 5601)
[[ "$mapping" =~ ^127\.0\.0\.1:[0-9]+$ ]]
status=$(curl -fsS --max-time 15 "http://$mapping/api/status")
jq -e '.version.number == "7.17.0" and (.status.overall.level == "available" or .status.overall.state == "green")' <<<"$status" >/dev/null
echo "Kibana readiness / version 7.17.0: PASS ($(jq -r '.status.overall.level // .status.overall.state' <<<"$status"))"
if [[ "${VERIFY_DEMO:-0}" == 1 ]]; then
  count=$("${C[@]}" exec -T elasticsearch curl -fsS --max-time 10 http://localhost:9200/rikkei-ss17-bai01-demo-logs/_count)
  jq -e '.count == 1 and ._shards.failed == 0' <<<"$count" >/dev/null
  search=$(curl -fsS --max-time 15 -X POST "http://$mapping/api/console/proxy?path=rikkei-ss17-bai01-demo-logs%2F_search&method=GET" -H 'kbn-xsrf: ss17-verification')
  jq -e '.hits.total.value == 1 and .hits.hits[0]._source.service == "rikkei-logging-demo" and .hits.hits[0]._source.message == "Elasticsearch and Kibana connectivity verified"' <<<"$search" >/dev/null
  echo 'Elasticsearch integration via Kibana Console API: PASS (1 synthetic document)'
else
  echo 'Synthetic index verification: SKIP (enable with VERIFY_DEMO=1)'
fi
echo 'Overall verification: PASS'
