#!/usr/bin/env bash
# sheet.sh <dir> <out.jpg> [cols]: a contact sheet of every png in a folder, in name order (for looking at previews)
cd "$(dirname "$0")"; D=$1; T=$(mktemp -d); i=0
for f in $(ls $D/*.png | sort); do cp "$f" "$T/$(printf s_%03d.png $i)"; i=$((i+1)); done
C=${3:-4}; R=$(( (i + C - 1) / C ))
ffmpeg -v error -y -i "$T/s_%03d.png" -vf "scale=640:-2,tile=${C}x${R}:padding=3" -frames:v 1 "$2"; rm -rf "$T"; echo "$2 ($i frames)"
