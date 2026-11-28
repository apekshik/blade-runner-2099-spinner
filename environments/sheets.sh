#!/usr/bin/env bash
# sheets.sh [dir]: small review sheets (reference beside render) of whatever is in dir (default renders/test)
cd "$(dirname "$0")"; T=${1:-renders/test}; R=../spinner/refs
ffmpeg -v error -y -i $R/ref_9.jpg -i $T/street_tall.png -i $R/ref_10.jpg -i $T/towers_tall.png -filter_complex "[0]scale=-2:1000[a];[1]scale=-2:1000[b];[2]scale=-2:1000[c];[3]scale=-2:1000[d];[a][b][c][d]hstack=inputs=4" -q:v 3 $T/sheet_a.jpg
ffmpeg -v error -y -i $R/ref_11.jpg -i $T/field_tall.png -filter_complex "[0]scale=-2:1000[a];[1]scale=-2:1000[b];[a][b]hstack=inputs=2" -q:v 3 $T/sheet_b.jpg
ffmpeg -v error -y -i $R/ref_12.jpg -i $T/city_wide.png -filter_complex "[0]crop=1100:865:65:0,scale=-2:700[a];[1]scale=-2:700[b];[a][b]hstack=inputs=2" -q:v 3 $T/sheet_c.jpg
echo sheets in $T
