#!/usr/bin/env bash
set -euo pipefail
image="cloudpulse:smoke"
docker build -t "$image" .
cid=$(docker run -d --read-only --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1::8000 "$image")
trap 'docker rm -f "$cid" >/dev/null' EXIT
port=$(docker port "$cid" 8000/tcp | awk -F: 'NR==1 {print $NF}')
url="http://127.0.0.1:$port"
for attempt in $(seq 1 30); do
  if curl -fsS "$url/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS "$url/health"
test "$(curl -sS -o /dev/null -w '%{http_code}' -X POST "$url/demo/fail")" = 404
test "$(curl -sS -o /dev/null -w '%{http_code}' -X POST "$url/demo/reset")" = 404
test "$(docker exec "$cid" id -u)" = 10001
echo "Container health, disabled demo endpoints and non-root execution verified."
