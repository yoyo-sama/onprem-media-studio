#!/usr/bin/env bash
# FastVideo update bench on a GB10: the FastVideo of today against a newer one, without and with
# its dense FP4 prefix attention, on past h3-r2v renders of the studio (docs/H3.md).
#
#   bench.sh build              builds the image studio:fastvideo-bench; the studio keeps running
#   bench.sh check              imports the new FastVideo in its image, renders nothing
#   bench.sh list               past renders that can be replayed
#   bench.sh prepare JOB[:SEEDS]... copies these renders' requests and references into the bench folder
#   bench.sh render [VARIANT..] STOPS the studio, renders, starts it again (also after an error)
#   bench.sh compare            face report and contact sheets
#
# The studio's image, repository, data and settings are never changed: renders go to $BENCH, the
# models are mounted read-only, and both FastVideo versions run the same studio code (this clone's).
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
BENCH=${BENCH:-$HOME/fastvideo-bench}
STUDIO=${STUDIO:-http://localhost:8090}
PORT=${PORT:-8099}
SEEDS=${SEEDS:-2}
# FastVideo main of 2026-12-22.
NEW_REF=${NEW_REF:-1b96b7ad978ad60377546a1fd3e1f069c14b0d58}
NEW_IMAGE=studio:fastvideo-bench
ZOO=https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models

studio_data() { docker inspect studio --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}'; }

idle() {
  curl -fsS "$STUDIO/api/health" | python3 -c '
import json, sys
h = json.load(sys.stdin)
sys.exit(0 if not h["queue"] and not h["downloads"] else "The studio is busy: %s job(s), %s download(s). Nothing done."
         % (h["queue"], h["downloads"]))'
}

build() {
  idle
  docker build -f "$REPO/docker/Dockerfile" --build-arg FASTVIDEO_REF="$NEW_REF" \
    --build-arg STUDIO_COMMIT="$(git -C "$REPO" rev-parse HEAD)" -t "$NEW_IMAGE" "$REPO"
}

check() {
  docker run --rm --gpus all -v "$REPO/studio:/app/studio:ro" -v "$HERE:/bench:ro" "$NEW_IMAGE" \
    python /bench/serve.py --check
}

prepare() {
  mkdir -p "$BENCH/data/models"
  python3 "$HERE/bench.py" prepare --studio "$STUDIO" --data "$(studio_data)" --bench "$BENCH" "$@"
  fetch 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4 face_detection_yunet/face_detection_yunet_2023mar.onnx
  fetch 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79 face_recognition_sface/face_recognition_sface_2021dec.onnx
}

fetch() {
  local file=$BENCH/${2##*/}
  [ -f "$file" ] || curl -fsSL -o "$file" "$ZOO/$2"
  echo "$1  $file" | sha256sum -c --quiet
}

variant() {
  local name=$1 image=$NEW_IMAGE env=() ok=0
  case $name in
    current) image=$(docker inspect studio --format '{{.Image}}') ;;
    new)     env=(-e FASTVIDEO_H3_ADALN_CACHE=1) ;;
    new-fp4) env=(-e FASTVIDEO_H3_ADALN_CACHE=1 -e FASTVIDEO_H3_VSA_PREFIX_DENSE_FP4=1) ;;
    *) echo "Unknown variant $name (current, new, new-fp4)" >&2; return 1 ;;
  esac
  docker run -d --name fastvideo-bench --gpus all --ipc host -p "127.0.0.1:$PORT:8090" "${env[@]}" \
    -v "$BENCH/data:/data" -v "$DATA/models:/data/models:ro" \
    -v "$REPO/studio:/app/studio:ro" -v "$HERE:/bench:ro" "$image" python /bench/serve.py >/dev/null
  for _ in $(seq 60); do
    curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && break
    sleep 2
  done
  python3 "$HERE/bench.py" render --server "http://127.0.0.1:$PORT" --bench "$BENCH" --variant "$name" --seeds "$SEEDS" || ok=1
  docker logs fastvideo-bench > "$BENCH/log-$name.txt" 2>&1
  grep -E '^(render|engine|bench):' "$BENCH/log-$name.txt" || true
  # The container writes as root: leave files the user can delete.
  docker exec fastvideo-bench chown -R "$(id -u):$(id -g)" /data/output /data/cache 2>/dev/null || true
  docker rm -f fastvideo-bench >/dev/null
  return $ok
}

restore() {
  docker rm -f fastvideo-bench >/dev/null 2>&1 || true
  docker start studio >/dev/null && echo "The studio is started again."
}

render() {
  [ -f "$BENCH/cases.json" ] || { echo "Run prepare first." >&2; exit 1; }
  check   # never stop the studio for a FastVideo that does not even import
  DATA=$(studio_data)
  idle
  trap restore EXIT
  docker stop studio >/dev/null   # its engines and the bench's do not fit together
  for name in "${@:-current new new-fp4}"; do
    for v in $name; do variant "$v" || echo "$v failed, see $BENCH/log-$v.txt"; done
  done
}

compare() {
  local done_=()
  for v in current new new-fp4; do [ -f "$BENCH/times-$v.json" ] && done_+=("$v"); done
  docker run --rm --user "$(id -u):$(id -g)" -v "$BENCH:/out" -v "$HERE:/bench:ro" "$NEW_IMAGE" \
    python /bench/faces.py /out "${done_[@]}"
}

command=${1:-}; shift || true
case $command in
  build|check|prepare|render|compare) "$command" "$@" ;;
  list) python3 "$HERE/bench.py" list --studio "$STUDIO" ;;
  *) sed -n '2,14p' "$0"; exit 2 ;;
esac
