#!/bin/bash
# go.sh [build args] -- <render mode> <views...>: rebuild, render the named views, make the comparisons.
#   ./go.sh -- clay ref1 ref5        ./go.sh --noint -- color ref6 ref8
cd "$(dirname "$0")"
BL="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
bargs=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do bargs+=("$1"); shift; done; shift
"$BL" -b --factory-startup --python build_spinner.py -- "${bargs[@]}" 2>&1 | grep -E "GROUPS|Error|error|Traceback|SAVED|File |line |MISSING|WARN" | head -30
[ $# -eq 0 ] && exit 0
mode=$1; shift
"$BL" -b spinner.blend --python render_spinner.py -- "$mode" "$@" 2>&1 | grep -E "Error|Traceback|File |line " | head
refs=(); for v in "$@"; do case $v in ref[0-9]) refs+=("$v");; esac; done
[ ${#refs[@]} -gt 0 ] && ./compare.sh "$mode" "${refs[@]}"
echo rendered "$@"
