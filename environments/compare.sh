#!/usr/bin/env bash
# compare.sh [dir]: each set's render beside its reference frame, into <dir>/cmp_<set>.jpg (default dir: renders/final).
#   street, towers, field: the reference is an upright crop, so it stands left of the upright render (same height).
#   city: the reference is a screenshot; its picture area (x 65 to 1165) stands above the same-shaped middle of the wide render.
cd "$(dirname "$0")"; D=${1:-renders/final}; R=../spinner/refs
for pair in street:ref_9 towers:ref_10 field:ref_11; do
  s=${pair%%:*}; r=${pair##*:}
  [ -f "$D/${s}_tall.png" ] && ffmpeg -v error -y -i "$R/$r.jpg" -i "$D/${s}_tall.png" -filter_complex "[0]scale=-2:1920[a];[1]scale=-2:1920[b];[a][b]hstack=inputs=2" -q:v 2 "$D/cmp_$s.jpg" && echo "cmp_$s.jpg"
done
[ -f "$D/city_wide.png" ] && ffmpeg -v error -y -i "$R/ref_12.jpg" -i "$D/city_wide.png" -filter_complex "[0]crop=1100:865:65:0,scale=1374:1080[a];[1]scale=1920:1080,crop=1374:1080[b];[a][b]vstack=inputs=2" -q:v 2 "$D/cmp_city.jpg" && echo "cmp_city.jpg"
exit 0
