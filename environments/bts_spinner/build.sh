#!/usr/bin/env bash
# The making-of cut of the spinner alone (1920x1080, 24 fps, silent).  Laid out like environments/bts/build.sh.
#   bash build.sh [segment ...]       none = every segment, then the join -> spinner_bts.mp4
#   TE=0 bash build.sh                the same cut without captions      -> spinner_bts_clean.mp4
#   bash build.sh join                only the join (after remaking single segments);  bash build.sh small  the 720p copy
# Segments, in order (each is the farm render of one shot of studio.py, frames/<shot>/f_####.png):
#   BUILD                  the car going together in the order of build_spinner.py, beside the figure
#   ENG POD ROOF TAIL      close passes: engine bay, a pod, the roof equipment, the tail, their parts going in again
#   CAB                    the doors lift and the cabin goes in, in the order of interior.py
#   SURF LAMP              grey, the baked surfaces sweeping over it, the lamps coming on; a pod lamp close
#   DIRT                   the cabin: grey, AnyWreck's six masks as colours painted on it, the finished surfaces
#   STICKS PEDALS ROLLER DOORS   what moves, moving through its range
#   B1 B2                  two views of the finished car
# Groups of segments are joined by a dip to black; inside a group the cuts are straight (and the big line "What moves"
# stays up across the four cuts of its group: a caption that starts at -1 or ends after its segment does not fade there).
# Every number in a caption is from the build's own printout (work/prep.log, parts.json) or from spinner/NOTES.md and PARTS.md.
# Needs the rendered frames in frames/ (not in the repository: farm.sh full <shot> makes them); writes text/, seg/, seg_clean/.
set -e
cd "$(dirname "$0")"
O=seg; NAME=spinner_bts
[ "${TE:-1}" = 0 ] && { O=seg_clean; NAME=spinner_bts_clean; }
mkdir -p $O text
[ -f font.ttf ] || cp /c/Windows/Fonts/bahnschrift.ttf font.ttf
ENC="-c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -r 24"
ORDER="BUILD ENG POD ROOF TAIL CAB SURF LAMP DIRT STICKS PEDALS ROLLER DOORS B1 B2"
want() { [ $# -eq 0 ] && return 0; for s in "$@"; do [ "$s" = "$SEG" ] && return 0; done; return 1; }
# a caption at the top left: a big line and a small one under it, on screen from $4 to $5 seconds (text comes from files)
capt() {
  printf '%s' "$2" > text/$1_a.txt; printf '%s' "$3" > text/$1_b.txt
  local al="clip((t-$4)/0.3,0,1)*clip(($5-t)/0.3,0,1)"
  local bx="box=1:boxcolor=black@0.5:boxborderw=12"
  local s="drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1_a.txt:fontsize=50:fontcolor=white:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=80:y=64:$bx:alpha='$al'"
  [ -n "$3" ] && s="$s,drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1_b.txt:fontsize=30:fontcolor=white@0.9:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=82:y=132:$bx:alpha='$al'"
  echo "$s"
}
# a small line at the bottom left
label() {
  printf '%s' "$2" > text/$1.txt
  echo "drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1.txt:fontsize=30:fontcolor=white@0.88:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=80:y=h-92:alpha='clip((t-$3)/0.3,0,1)*clip(($4-t)/0.3,0,1)'"
}
# one word of a legend: id, text, colour, x, y, from, to
word() {
  printf '%s' "$2" > text/$1.txt
  echo "drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1.txt:fontsize=30:fontcolor=$3:shadowcolor=black@0.9:shadowx=2:shadowy=2:x=$4:y=$5:box=1:boxcolor=black@0.5:boxborderw=8:alpha='clip((t-$6)/0.3,0,1)*clip(($7-t)/0.3,0,1)'"
}
fades() {     # seconds, io | i | o | -
  local f="null"
  case $2 in
    io) f="fade=in:st=0:d=0.4,fade=out:st=$(awk "BEGIN{print $1-0.4}"):d=0.4";;
    i)  f="fade=in:st=0:d=0.4";;
    o)  f="fade=out:st=$(awk "BEGIN{print $1-0.4}"):d=0.4";;
  esac
  echo "$f"
}
# seg <segment> <shot> <fades> <seconds to keep, 0 = all> ["from|to|big line|small line" ...]   ($EXTRA: more filters)
seg() {
  SEG=$1; local shot=$2 fade=$3 keep=$4; shift 4
  local n=$(ls frames/$shot/f_*.png | wc -l); local d=$(awk "BEGIN{print $n/24}")
  [ "$keep" != 0 ] && d=$keep
  local vf="" i=0 e a b big small
  for e in "$@"; do
    IFS='|' read -r a b big small <<< "$e"
    vf="$vf$(capt ${SEG}_$i "$big" "$small" $a $b),"; i=$((i+1))
  done
  [ -n "$EXTRA" ] && vf="$vf$EXTRA,"
  ffmpeg -v error -y -framerate 24 -start_number 1 -i frames/$shot/f_%04d.png -vf "$vf$(fades $d $fade)" -t $d $ENC $O/$SEG.mp4
  echo "$SEG $d s"
}

EXTRA=""
SEG=BUILD; want "$@" && seg BUILD build io 18.0 \
  "0.4|2.0|The car, built by script|Blender Python, part by part. No generated mesh" \
  "2.2|4.5|Hull|the rear hull is a loft through five stations of six points. 18 parts" \
  "4.7|6.1|Doors|skin with three openings, gaskets, glass, hinge, release. 32 parts" \
  "6.2|7.7|Windshield and cowl|frame, glass, wipers, header, pillars, louvred cowl. 30 parts" \
  "7.8|9.2|Engine bay|43 parts" \
  "9.3|11.1|Pods|shell, plates, lamp, grab handle, roller. 44 parts" \
  "11.2|12.6|Roof equipment|fin, antenna, scanner, cable loom. 33 parts" \
  "12.7|14.1|Tail|deck bay, lamps, fins, rear roller. 28 parts" \
  "14.2|14.8|Belly|10 parts" \
  "14.9|17.7|Cabin|855 more. In all 1,093 parts written, 1,327 after mirroring: 469,251 triangles"
SEG=ENG; want "$@" && seg ENG eng i 4.5 "0.4|4.25|Engine bay|a finned drum with sixteen plate fins, bracket, canister, pipes, two lamp strips"
SEG=POD; want "$@" && seg POD pod - 4.75 "0.3|4.5|Pod|shell, outer plate with two pockets and two slots, lamp in a raised surround, grab handle, roller"
SEG=ROOF; want "$@" && seg ROOF roof - 4.5 "0.3|4.25|Roof equipment|wedge fin with eight slats, antenna, scanner in a tube cage"
SEG=TAIL; want "$@" && seg TAIL tail o 4.5 "0.3|4.2|Tail|deck bay with two hatch plates, two lamps, ten fins, the rear roller. Every part is real geometry"
SEG=CAB; want "$@" && seg CAB cab io 11.75 \
  "0.4|2.5|The cabin|interior.py and fittings.py, in through the doors" \
  "2.6|3.9|Seats|moulded shell, cushion pleated across, headrest, rails, recline lever, buckle" \
  "4.0|5.8|Console|side panel with twelve keys, two levers in gates, seven toggles, switch bank, tablet" \
  "5.9|7.4|Dash|three gauges, a switch panel, a grab bar, a glove door" \
  "7.5|8.3|Monitor|hooded, with a bar of fourteen thumbwheels under it" \
  "8.4|9.7|Sticks and pedals|twin struts, frame, spring, twin grips. Cast lattice pedals" \
  "9.8|11.45|Overhead and door liners|three radios, a hand microphone. 341 modelled fasteners in the fittings pass, 207 of them on the cabin fittings"
SEG=SURF; want "$@" && seg SURF surf i 8.75 \
  "0.4|5.4|Surfaces|paint, dust, streaks and chips as procedural shaders, baked to 79 texture maps" \
  "5.8|8.5|Lamps|six LED panels on one emissive mesh"
SEG=LAMP; want "$@" && seg LAMP lamp o 0 "0.3|3.2|Pod lamp|three blocks of 8 by 5 amber LEDs behind a lens. The top row burns white"
EXTRA="$(word DIRT_w0 'staining' 0xF2A077 82 196 2.0 3.9),$(word DIRT_w1 'grime' 0x6FCB7F 82 240 2.0 3.9),$(word DIRT_w2 'edge wear' 0xF2F2F2 82 284 2.0 3.9),$(word DIRT_w3 'run marks' 0x7DB4FF 82 328 2.0 3.9),$(word DIRT_w4 'soil' 0xF0DC6A 82 372 2.0 3.9),$(word DIRT_w5 'damp' 0xB78BE0 82 416 2.0 3.9)"
SEG=DIRT; want "$@" && seg DIRT dirt io 7.0 \
  "0.4|3.9|Cabin dirt|placed by AnyWreck, not by eye: six masks on a grid of 1 cm cells" \
  "4.2|6.7|Wear and dirt|grime in hollows, tarnished alloy, rubbed edges, dust, stained leather"
EXTRA=""
SEG=STICKS; want "$@" && seg STICKS sticks i 0 "0.3|9|What moves|control sticks: 18 degrees forward to 8 back, on the bracket pin"
SEG=PEDALS; want "$@" && seg PEDALS pedals - 0 "-1|9|What moves|pedals: 0 to 20 degrees on the cross shaft"
SEG=ROLLER; want "$@" && seg ROLLER roller - 0 "-1|9|What moves|three rollers, free on their axles"
SEG=DOORS; want "$@" && seg DOORS doors o 0 "-1|4.1|What moves|scissor doors: 0 to 78 degrees about a hinge that leans 15 degrees"
SEG=B1; want "$@" && seg B1 b1 i 0
EXTRA="$(label B2_l '5.3 m long. 20 meshes, 469,251 triangles, 79 texture maps, about 3,400 lines of Python' 0.8 5.2)"
SEG=B2; want "$@" && seg B2 b2 o 0
EXTRA=""

if [ $# -eq 0 ] || [[ " $* " == *" join "* ]]; then
  : > $O/list.txt
  for s in $ORDER; do echo "file '$s.mp4'" >> $O/list.txt; done
  ffmpeg -v error -y -f concat -safe 0 -i $O/list.txt -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p -movflags +faststart $O/silent.mp4
  cp $O/silent.mp4 $NAME.mp4
  echo "wrote $NAME.mp4 $(ffprobe -v error -show_entries format=duration -of csv=p=0 $NAME.mp4) s"
fi
if [[ " $* " == *" small "* ]]; then     # the captioned cut at 1280x720 for a phone, under 28 MB
  for p in 1 2; do ffmpeg -v error -y -i spinner_bts.mp4 -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow -b:v ${RATE:-2000k} -pass $p -passlogfile x264_2pass -pix_fmt yuv420p -an -movflags +faststart $([ $p = 1 ] && echo "-f null -" || echo spinner_bts_720p_small.mp4); done; rm -f x264_2pass*
  ls -la spinner_bts_720p_small.mp4
fi
