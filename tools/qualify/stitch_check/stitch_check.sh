#!/usr/bin/env bash
# Long take on a GB10: the take cut out of its clips against the same clips decoded at once
# (docs/LONG-VIDEO.md § No second decoding).
#
#   stitch_check.sh        STOPS the studio, renders a segment from text and two that continue it,
#                          assembles them both ways, compares, starts the studio again (also after
#                          an error)
#
# The studio's image, repository, data and settings are never changed: this clone's code runs in
# that image, renders go to $OUT, the models are mounted read-only.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
OUT=${OUT:-$HOME/stitch-check}
STUDIO=${STUDIO:-http://localhost:8090}
NAME=stitch-check

curl -fsS "$STUDIO/api/health" | python3 -c '
import json, sys
h = json.load(sys.stdin)
sys.exit(0 if not h["queue"] and not h["downloads"] else "The studio is busy: %s job(s), %s download(s). Nothing done."
         % (h["queue"], h["downloads"]))'
IMAGE=$(docker inspect studio --format '{{.Image}}')
DATA=$(docker inspect studio --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}')
[ -d "$DATA/models" ] || { echo "No models in '$DATA'. Nothing done." >&2; exit 1; }
mkdir -p "$OUT/data/models"

restore() {
  docker logs "$NAME" > "$OUT/log.txt" 2>&1 || true
  # The container writes as root: leave files the user can delete.
  docker exec "$NAME" chown -R "$(id -u):$(id -g)" /data/output /data/report 2>/dev/null || true
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker start studio >/dev/null && echo "The studio is started again."
}
trap restore EXIT
docker stop studio >/dev/null   # its engines and these do not fit together
docker run -d --name "$NAME" --gpus all --ipc host -v "$OUT/data:/data" -v "$DATA/models:/data/models:ro" \
  -v "$REPO/studio:/app/studio:ro" -v "$HERE:/check:ro" "$IMAGE" python -m studio >/dev/null
docker exec "$NAME" python /check/stitch_check.py
docker logs "$NAME" 2>&1 | grep -E '^(render|engine):' || true
