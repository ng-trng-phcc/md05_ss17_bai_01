#!/usr/bin/env bash
# Set only the endpoint of this process; never changes the shared Docker context.
set -euo pipefail
if [[ -z "${DOCKER_HOST:-}" && ! -S /var/run/docker.sock && -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock" ]]; then
  export DOCKER_HOST="unix://${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
fi
exec docker "$@"
