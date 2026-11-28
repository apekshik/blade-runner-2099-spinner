#!/bin/bash
# compare.sh <mode> <view...>: reference above, render below, one jpg per view in renders/
cd "$(dirname "$0")"; mode=$1; shift
for v in "$@"; do
  n=${v#ref}
  ffmpeg -loglevel error -y -i refs/ref_$n.jpg -i renders/${mode}_$v.png -filter_complex "[0]scale=1240:-2[a];[1]scale=1240:-2[b];[a][b]vstack" -q:v 3 renders/cmp_${mode}_$v.jpg
done
