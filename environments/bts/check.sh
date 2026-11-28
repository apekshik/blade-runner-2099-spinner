#!/usr/bin/env bash
# check.sh <shot> [step]: build bts/studio/<shot>.blend and make a grey Workbench contact sheet of every <step>th frame
# (a viewport-style check on this machine: framing and timing only, no light).  -> bts/check/<shot>.jpg
cd "$(dirname "$0")"; S=$1; STEP=${2:-24}; [ -f ../../local.sh ] && . ../../local.sh          # BLENDER, if set there
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
[ "$NOBUILD" = 1 ] || "$B" -b --factory-startup --python studio.py -- $S 2>&1 | grep -E "^[A-Z_]+ |camera:|SAVED|Error|Traceback|line [0-9]+" 
N=$("$B" -b studio/$S.blend --python-expr "import bpy; print('NFRAMES', bpy.context.scene.frame_end)" 2>/dev/null | grep NFRAMES | cut -d' ' -f2)
rm -rf check/$S; mkdir -p check/$S
"$B" -b studio/$S.blend --python render_frames.py -- 1 $N "$(pwd -W)/check/$S" --step $STEP --scale 25 --workbench 2>&1 | grep -E "Error|Traceback" 
i=0; for f in check/$S/f_*.png; do mv "$f" "$(printf check/$S/s_%03d.png $i)"; i=$((i+1)); done
ffmpeg -v error -y -i "check/$S/s_%03d.png" -vf "tile=4x4:padding=4" -frames:v 1 check/$S.jpg && echo "check/$S.jpg ($N frames)"
