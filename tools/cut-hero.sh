#!/bin/sh
# Usage: tools/cut-hero.sh path/to/stadium-to-locker.mp4
# Cuts the Flow video into public/hero/001.webp ... and writes public/hero/meta.json
set -e
IN="$1"; OUT="$(dirname "$0")/../public/hero"
[ -f "$IN" ] || { echo "give the video path"; exit 1; }
mkdir -p "$OUT"; rm -f "$OUT"/*.webp
ffmpeg -loglevel error -i "$IN" -vf "fps=24,scale=1280:-2" -c:v libwebp -quality 72 "$OUT/%03d.webp"
N=$(ls "$OUT"/*.webp | wc -l | tr -d ' ')
printf '{"count":%s,"fps":24}\n' "$N" > "$OUT/meta.json"
echo "wrote $N frames"
