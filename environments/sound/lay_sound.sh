#!/usr/bin/env bash
# lay_sound.sh <picture.mp4> [sound.wav]: puts the approved lift-off mix (street_liftoff_mix_v1_approved.wav, approved by
# ear on 2026-11-28) on a render of the street shot, without mixing it again. Writes <picture's name>_sound.mp4 here.
# The mix is cut to the move's times (lamps 0.5 s, jets 2.3 s, passes at 13.8 s and 16.1 s). If the move is retimed,
# change the times in mix_street.mjs and make a new mix instead; this script only warns when the lengths differ.
cd "$(dirname "$0")"; PIC="$1"; WAV="${2:-street_liftoff_mix_v1_approved.wav}"
[ -f "$PIC" ] || { echo "no picture: $PIC"; exit 1; }
dp=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$PIC"); dw=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$WAV")
node -e 'const [p,w]=process.argv.slice(1).map(Number); if (Math.abs(p-w)>0.05) console.log(`WARNING: picture is ${p.toFixed(2)} s, sound is ${w.toFixed(2)} s`); else console.log(`lengths match: ${p.toFixed(2)} s`)' "$dp" "$dw"
OUT="$(basename "${PIC%.*}")_sound.mp4"
ffmpeg -v error -y -i "$PIC" -i "$WAV" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "$OUT" && echo "WROTE $(pwd -W)/$OUT"
