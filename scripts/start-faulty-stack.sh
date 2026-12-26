#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
D=(bash scripts/docker-lab.sh)
C=("${D[@]}" compose -p rikkei-ss17-bai01)
available=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)
echo "MemAvailable before startup: $available KiB"
(( available >= 4 * 1024 * 1024 )) || { echo 'Resource gate BLOCKED: need >=4 GiB available'; exit 1; }
echo 'Resource gate: admitted with monitoring; no delegated memory controller.'
"${C[@]}" config -q
"${C[@]}" config --format json | jq -e '.services.kibana.environment.ELASTICSEARCH_HOSTS == "http://elasticsearch:9300"' >/dev/null
echo 'Faulty application configuration: port 9300 (Compose syntax is valid)'
for name in rikkei-ss17-bai01-elasticsearch rikkei-ss17-bai01-kibana; do
  if "${D[@]}" inspect "$name" >/dev/null 2>&1; then echo "Conflict: $name already exists"; exit 1; fi
done
for image in docker.elastic.co/elasticsearch/elasticsearch:7.17.0 docker.elastic.co/kibana/kibana:7.17.0; do
  "${D[@]}" image inspect --format 'Image={{.RepoTags}} Architecture={{.Os}}/{{.Architecture}} Digest={{.RepoDigests}} Size={{.Size}}' "$image"
done
"${D[@]}" run --rm --network none --name rikkei-ss17-bai01-image-check --entrypoint /bin/bash docker.elastic.co/elasticsearch/elasticsearch:7.17.0 -c 'command -v curl; curl --version | head -1; ulimit -Sn; ulimit -Hn'
cp docker-compose.yml docs/evidence/faulty-active-compose.yml
"${C[@]}" up -d --wait-timeout 180
"${C[@]}" ps
"${D[@]}" inspect --format 'ID={{.Id}} Image={{.Config.Image}} State={{.State.Status}} OOMKilled={{.State.OOMKilled}} Volumes={{json .Mounts}}' rikkei-ss17-bai01-elasticsearch rikkei-ss17-bai01-kibana
"${D[@]}" inspect --format '{{range .Config.Env}}{{println .}}{{end}}' rikkei-ss17-bai01-kibana | grep '^ELASTICSEARCH_HOSTS='
