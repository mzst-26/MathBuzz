#!/bin/sh
# Re-render the lesson clips into web/public/mathbuzz/clips/ (720p30, <2 MB each).
set -e
cd "$(dirname "$0")"
# Manim CE renders on the CPU (Cairo); this only reports a hardware h264 encoder that ffmpeg could use
enc=$(PATH=/opt/homebrew/bin:$PATH ffmpeg -hide_banner -encoders 2>/dev/null | grep -oE "h264_(videotoolbox|nvenc)" | head -1 || true)
[ -n "$enc" ] && echo "note: ffmpeg offers $enc (Manim itself renders on the CPU)"
OUT=../../web/public/mathbuzz/clips; mkdir -p "$OUT"
for pair in StraightLines:straight-lines Quadratics:quadratics Fractions:fractions LinearEquations:linear-equations Transformations:transformations Exponentials:exponentials Negatives:negatives; do
  scene=${pair%%:*}; id=${pair##*:}
  PATH=/opt/homebrew/bin:$PATH .venv/bin/manim -qm --media_dir media clips.py "$scene" -o "$id.mp4" >/dev/null 2>&1
  f=media/videos/clips/720p30/$id.mp4
  if [ "$(stat -f%z "$f")" -gt 2000000 ]; then ffmpeg -y -loglevel error -i "$f" -crf 30 -pix_fmt yuv420p "$OUT/$id.mp4"; else cp "$f" "$OUT/$id.mp4"; fi
done
