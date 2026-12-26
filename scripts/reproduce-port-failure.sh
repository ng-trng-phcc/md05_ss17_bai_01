#!/usr/bin/env bash
# Optional controlled regression, NOT run during the original evidence session.
# Keeps docker-compose.yml corrected, uses a temporary override, restores on exit.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
D=(bash scripts/docker-lab.sh)
C=("${D[@]}" compose -p rikkei-ss17-bai01)
[[ "${1:-}" == --confirm-local-lab ]] || { echo 'Usage: reproduce-port-failure.sh --confirm-local-lab'; exit 2; }
bash scripts/verify-stack.sh
available=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)
(( available >= 3 * 1024 * 1024 )) || { echo 'Insufficient headroom (need >=3 GiB)'; exit 1; }
es_before=$("${D[@]}" inspect --format '{{.Id}}' rikkei-ss17-bai01-elasticsearch)
volume_before=$("${D[@]}" inspect --format '{{json .Mounts}}' rikkei-ss17-bai01-elasticsearch)
mkdir -p .runtime
override=$(mktemp "$PWD/.runtime/faulty-port.XXXXXX.yml")
restore() {
  rc=$?
  trap - EXIT INT TERM
  echo 'Restoring corrected Kibana environment (9200)'
  "${C[@]}" up -d --no-deps --force-recreate kibana || rc=1
  python3 scripts/wait-kibana.py || rc=1
  bash scripts/verify-stack.sh || rc=1
  rm -f -- "$override"
  exit "$rc"
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cat >"$override" <<'YAML'
services:
  kibana:
    environment:
      ELASTICSEARCH_HOSTS: "http://elasticsearch:9300"
YAML
F=("${D[@]}" compose -p rikkei-ss17-bai01 -f docker-compose.yml -f "$override")
"${F[@]}" config -q
"${F[@]}" up -d --no-deps --force-recreate kibana
mapping=$("${C[@]}" port kibana 5601)
observed=0
for ((attempt=1;attempt<=45;attempt++)); do
  logs=$("${C[@]}" logs --no-color --tail=150 kibana)
  code=$(curl -sS --max-time 3 -o .runtime/not-ready.txt -w '%{http_code}' "http://$mapping/api/status" || true)
  if grep -q 'Unable to retrieve version information from Elasticsearch' <<<"$logs" && [[ "$code" == 503 ]] && grep -q 'Kibana server is not ready yet' .runtime/not-ready.txt; then
    printf '%s\n' "$logs"
    echo 'Controlled wrong-port failure: observed genuine Elasticsearch error and HTTP 503'
    observed=1
    break
  fi
  sleep 3
done
(( observed == 1 ))
[[ "$es_before" == "$("${D[@]}" inspect --format '{{.Id}}' rikkei-ss17-bai01-elasticsearch)" ]]
[[ "$volume_before" == "$("${D[@]}" inspect --format '{{json .Mounts}}' rikkei-ss17-bai01-elasticsearch)" ]]
