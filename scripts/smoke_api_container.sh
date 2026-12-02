#!/usr/bin/env bash
# Verify the published HTTP endpoint of an API image on the current Docker host.
set -euo pipefail

image="${1:?Usage: bash scripts/smoke_api_container.sh IMAGE}"
container=$(docker run --detach --publish 127.0.0.1::8080 "$image")

cleanup() {
  local status=$?
  if (( status != 0 )); then
    docker inspect --format 'Container state: {{json .State}}' "$container" >&2 || true
    docker logs "$container" >&2 || true
  fi
  docker rm --force "$container" >/dev/null || true
}
trap cleanup EXIT

address=$(docker port "$container" 8080/tcp)
url="http://$address/api/v1/health"
deadline=$((SECONDS + 120))

while (( SECONDS < deadline )); do
  if [[ "$(docker inspect --format '{{.State.Running}}' "$container")" != true ]]; then
    echo "API container exited before it became healthy." >&2
    exit 1
  fi

  if response=$(curl --fail --silent --max-time 5 "$url") &&
     jq --exit-status '.status == "ok"' <<< "$response" >/dev/null; then
    echo "API health check passed."
    exit 0
  fi
  sleep 2
done

echo "API health check timed out at $url." >&2
exit 1
