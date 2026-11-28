#!/usr/bin/env bash
# wear.sh: the cabin's dirt, from AnyWreck (https://github.com/apekshik/anywreck; set ANYWRECK in ../local.sh).  Run after every build_spinner.py and before farm.sh.
# A few minutes on the CPU, nothing on the network.  Writes textures/cabin_wear_*.png and saves spinner.blend.
#   WEAR=0.6 AGE=0.6 bash wear.sh        (WEAR: AnyWreck's rust / grime / edge wear amount; AGE: its run marks and soil)
# The cabin and the doors are aged in two runs (see wear_cabin.py), side by side.
cd "$(dirname "$0")"; [ -f ../local.sh ] && . ../local.sh
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
AW="${ANYWRECK:?set ANYWRECK to a checkout of AnyWreck in ../local.sh (see ../local.example.sh)}"
W=$(pwd -W)
one() {   # severity 0 and no hits: the shape is not touched, only the surface is aged.  --res 300: cells of about 1.1 cm.
          # --detail 0: the meshes come already split (wear_cabin.py prep), AnyWreck keeps their topology
  "$B" -b spinner.blend --python wear_cabin.py -- prep $1 2>&1 | grep -E "^PREP|Error|Traceback"
  "$B" -b --factory-startup --python "$AW/pipeline/wreck.py" -- --input "$W/wear/$1_clean.blend" --output "$W/wear/$1_wear.blend" \
      --report "$W/wear/$1_wear_report.json" --severity 0 --hits "[]" --wear "${WEAR:-0.6}" --seed 7 --profile "$W/wear_cabin.json" \
      --res "${RES:-300}" --detail 0 --no-floor 2>&1 | grep -E "^\[wreck\] (sheet|REPORT)|Error|Traceback|could not" | cut -c1-400
  "$B" -b --factory-startup --python "$AW/pipeline/decay.py" -- --input "$W/wear/$1_wear.blend" --output "$W/wear/$1_decay.blend" \
      --report "$W/wear/$1_decay_report.json" --age "${AGE:-0.6}" --seed 3 --profile "$W/wear_cabin.json" 2>&1 | grep -E "^\[decay\] [a-zA-Z_]+: |Error|Traceback"
}
one cabin & one doors & wait
"$B" -b spinner.blend --python wear_cabin.py -- apply 2>&1 | grep -E "^APPLY|^GRID|^WROTE|Error|Traceback|WARN"
