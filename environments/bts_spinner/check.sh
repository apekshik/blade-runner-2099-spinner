#!/usr/bin/env bash
# check.sh <shot> [step] [scale%]: a grey Workbench contact sheet of every <step>th frame of a shot, on this machine
# (a viewport-style check: framing and timing only, no light, no glass, no floor).  -> check/<shot>.jpg
cd "$(dirname "$0")"; S=$1; STEP=${2:-24}; B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
N=$(node -e 'console.log(Math.round(require("./shots.json")[process.argv[1]]*24))' $S)
rm -rf check/$S; mkdir -p check/$S
"$B" -b --factory-startup --python studio.py -- $S --render 1 $N "$(pwd -W)/check/$S" --step $STEP --scale ${3:-33} --workbench 2>&1 | grep -E "^[A-Z_]+ |Error|Traceback|line [0-9]+" | grep -v "^Blender" | cut -c1-400
i=0; for f in check/$S/f_*.png; do mv "$f" "$(printf check/$S/s_%03d.png $i)"; i=$((i+1)); done
C=4; R=$(( (i + C - 1) / C ))
ffmpeg -v error -y -i "check/$S/s_%03d.png" -vf "tile=${C}x${R}:padding=4" -frames:v 1 check/$S.jpg && echo "check/$S.jpg ($N frames, $i shown)"
