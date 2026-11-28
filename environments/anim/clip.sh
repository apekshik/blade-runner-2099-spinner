#!/usr/bin/env bash
# clip.sh <set> <preview|final> [view] [tag]: the frames in anim/frames/<set>_<mode>/ as an H.264 clip at 24 fps,
# anim/<set>_<mode>_<view>[_tag].mp4.  Frames are <set>[_tag]_<view>_<frame>.png.
cd "$(dirname "$0")"; SET=$1; MODE=${2:-preview}; V=${3:-wide}; TAG=$4; N=$SET${TAG:+_$TAG}
first=$(ls frames/${SET}_$MODE/${N}_${V}_*.png 2>/dev/null | head -1 | sed -E 's/.*_([0-9]{4})\.png/\1/')
[ -z "$first" ] && { echo "no frames for $N $V in frames/${SET}_$MODE"; exit 1; }
ffmpeg -v error -y -framerate 24 -start_number $((10#$first)) -i "frames/${SET}_$MODE/${N}_${V}_%04d.png" -vf "crop=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -pix_fmt yuv420p -crf 14 -preset slow -movflags +faststart "${N}_${MODE}_${V}.mp4" && echo "anim/${N}_${MODE}_${V}.mp4"
