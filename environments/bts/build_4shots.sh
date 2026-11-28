#!/usr/bin/env bash
# The making-of cut with all four sets (the unfinished city included), beside build.sh, which is the three-set cut.
# The same edit, with its own segment folders and output names so it cannot overwrite the three-set cut (not run
# since it was given those).  Run from anywhere:
#   bash bts/build_4shots.sh [segment ...]       none = every segment, then the join -> bts/environments_bts_4shots.mp4
#   TE=0 bash bts/build_4shots.sh                the same cut without captions      -> bts/environments_bts_4shots_clean.mp4
#   bash bts/build_4shots.sh join                only the join (after remaking single segments)
# Segments, in order:
#   A              the finished street frame wiped to the same view in grey
#   K1 K2          the kit assembling: a piece of street front from modules.py, a tower from megastructures.py
#   CAR            the car set down group by group
#   S  S2          the street set going together; then its shot step by step (grey, light, haze, depth of field,
#                  the lamps-only render, the flare taken from it, grain)
#   T  T2          the towers set; its shot (grey, light, haze, mist, final)
#   F  FT F2       the panel field; its tower; its shot
#   C  C2          the city; its shot
#   Z1 Z2 Z3 Z4    the four finals (see "swapping the finals for moving shots" in NOTES.md)
# Sources: frames/<shot>/ (farm renders of bts/studio/<shot>.blend), frames/clay_<set>/ (the frame's camera in grey,
# the car arriving), stills/ (single steps of a shot), $FINALS (default bts/finals: the finished frames copied from
# environments/renders/final when the making-of was made).
set -e
cd "$(dirname "$0")"
O=seg_4shots; NAME=environments_bts_4shots
[ "${TE:-1}" = 0 ] && { O=seg_4shots_clean; NAME=environments_bts_4shots_clean; }
FIN=${FINALS:-finals}
mkdir -p $O text
cp -n /c/Windows/Fonts/bahnschrift.ttf font.ttf
ENC="-c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -r 24"
want() { [ $# -eq 0 ] && return 0; for s in "$@"; do [ "$s" = "$SEG" ] && return 0; done; return 1; }
# a caption at the top left: a big line and a small one under it, on screen from $4 to $5 seconds (text comes from files)
capt() {
  printf '%s' "$2" > text/$1_a.txt; printf '%s' "$3" > text/$1_b.txt
  local al="clip((t-$4)/0.35,0,1)*clip(($5-t)/0.35,0,1)"
  # a dark box behind each line: without it the small line cannot be read over a lit wall or a grey frame
  local bx="box=1:boxcolor=black@0.5:boxborderw=12"
  local s="drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1_a.txt:fontsize=50:fontcolor=white:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=80:y=64:$bx:alpha='$al'"
  [ -n "$3" ] && s="$s,drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1_b.txt:fontsize=30:fontcolor=white@0.9:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=82:y=132:$bx:alpha='$al'"
  echo "$s"
}
fades() { echo "fade=in:st=0:d=0.4,fade=out:st=$(awk "BEGIN{print $1-0.4}"):d=0.4"; }
# slow push-in on a still (the perspective filter resamples at sub-pixel positions, so the move does not step)
push() { echo "fps=24,scale=3840:2160:flags=lanczos,perspective=sense=source:eval=frame:interpolation=cubic:x0='W*(1-1/(1+$1*on))/2':y0='H*(1-1/(1+$1*on))/2':x1='W-W*(1-1/(1+$1*on))/2':y1='H*(1-1/(1+$1*on))/2':x2='W*(1-1/(1+$1*on))/2':y2='H-H*(1-1/(1+$1*on))/2':x3='W-W*(1-1/(1+$1*on))/2':y3='H-H*(1-1/(1+$1*on))/2',scale=1920:1080:flags=lanczos"; }

# studio <segment> <shot> <big caption> <small caption> [caption start, s]: a studio shot as rendered, captioned from 0.5 s
# (the street from 3.4 s: its figure fills the frame at first and the caption would lie across his head)
studio() {
  SEG=$1; local n=$(ls frames/$2/f_*.png | wc -l); local d=$(awk "BEGIN{print $n/24}")
  ffmpeg -v error -y -framerate 24 -start_number 1 -i frames/$2/f_%04d.png -vf "$(capt $1 "$3" "$4" ${5:-0.5} $(awk "BEGIN{print $d-0.3}")),$(fades $d)" -t $d $ENC $O/$1.mp4
}
# steps <segment> <set> <seconds of the grey shot> <big for grey> <small for grey> then "<png>|<seconds>|<big>|<small>" ...
# The grey shot of the car arriving (60 frames, last one held), then each step wiped in over the one before.
steps() {
  SEG=$1; local set=$2 L=$3; local X=0.7
  local in="-framerate 24 -start_number 1 -i frames/clay_$set/${set}_clay_%04d.png"
  # ZOOM="x:y:z:n" (optional): the grey shot starts magnified z times about pixel (x, y) and eases out to the whole
  # frame over n frames.  For the city, whose cars are 30 px long at 350 m: without it nobody sees them arrive.
  local zoom=""
  if [ -n "$ZOOM" ]; then
    IFS=':' read -r ax ay z0 zn <<< "$ZOOM"
    local z="(1+($z0-1)*pow(1-min(on/$zn\,1)\,2))"
    zoom=",perspective=sense=source:eval=frame:interpolation=cubic:x0='$ax-$ax/$z':y0='$ay-$ay/$z':x1='$ax+(W-$ax)/$z':y1='$ay-$ay/$z':x2='$ax-$ax/$z':y2='$ay+(H-$ay)/$z':x3='$ax+(W-$ax)/$z':y3='$ay+(H-$ay)/$z'"
  fi
  local fc="[0]tpad=stop_mode=clone:stop_duration=$(awk "BEGIN{print $L-2.5+$X}")$zoom,format=yuv420p,setsar=1[v0];" prev=v0 caps i=1 off
  off=$(awk "BEGIN{print $L-$X}")
  caps="$(capt $1_0 "$4" "$5" 0.4 $off)"
  shift 5
  for e in "$@"; do
    IFS='|' read -r png d big small <<< "$e"
    in="$in -loop 1 -t $(awk "BEGIN{print $d+$X+0.1}") -i $png"
    fc="$fc[$i]fps=24,scale=1920:1080:flags=lanczos,format=yuv420p,setsar=1[s$i];[$prev][s$i]xfade=transition=wipeleft:duration=$X:offset=$off[v$i];"
    local end=$(awk "BEGIN{print $off+$d}")
    caps="$caps,$(capt ${SEG}_$i "$big" "$small" $(awk "BEGIN{print $off+$X*0.6}") $end)"
    prev=v$i; off=$end; L=$(awk "BEGIN{print $off+$X}"); i=$((i+1))
  done
  ffmpeg -v error -y $in -filter_complex "$fc[$prev]$caps,$(fades $L)" -t $L $ENC $O/$SEG.mp4
}
# final <segment> <set> <label>: a finished frame, or the moving shot if end/<set>.mp4 exists
final() {
  SEG=$1
  printf '%s' "$3" > text/$1.txt
  local lab="drawtext=enable=${TE:-1}:fontfile=font.ttf:textfile=text/$1.txt:fontsize=30:fontcolor=white@0.85:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=80:y=h-90"
  if [ -f end/$2.mp4 ]; then
    local d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 end/$2.mp4)
    ffmpeg -v error -y -i end/$2.mp4 -vf "fps=24,scale=1920:1080:flags=lanczos,format=yuv420p,$lab,$(fades $d)" -an $ENC $O/$1.mp4
  else
    ffmpeg -v error -y -loop 1 -t 4 -i $FIN/$2_wide.png -vf "$(push 0.0003),format=yuv420p,$lab,$(fades 3.8)" -t 3.8 $ENC $O/$1.mp4
  fi
}

SEG=A; if want "$@"; then
ffmpeg -v error -y -loop 1 -t 8 -i $FIN/street_wide.png -loop 1 -t 8 -i frames/clay_street/street_clay_0060.png -filter_complex \
 "[0]fps=24,format=yuv420p,setsar=1[a];[1]fps=24,format=yuv420p,setsar=1[b];[a][b]xfade=transition=wipeleft:duration=1.3:offset=2.6,$(capt A 'Four shots, modelled by script' 'Blender and Python: a kit, and one build script per set' 4.1 7.0),$(fades 7.2)" -t 7.2 $ENC $O/A.mp4
fi
SEG=K1; want "$@" && studio K1 kit_street 'The kit' 'modules.py: 44 kinds of piece (wall bays, piers, cornices, pipes, lamps, props), each written once'
SEG=K2; want "$@" && studio K2 kit_tower 'The kit, at tower size' 'megastructures.py: a tower is a list of sections. This one: 206 m, 3,020 parts'
SEG=CAR; want "$@" && studio CAR car 'The car' 'its own asset, linked into every shot from one file'
SEG=S; want "$@" && studio S street 'The street' 'road, sidewalks, 15 building fronts, cables, dressing: 5,411 placed pieces from 596 meshes' 3.4
SEG=S2; want "$@" && steps S2 street 3.8 'The cars go in' 'linked from the car file, placed twice' \
  "stills/street_lit.png|2.2|Light|a sun beyond the far end, a cream sky, wet asphalt" \
  "stills/street_haze.png|2.2|Haze|a box of air 80 m deep" \
  "$FIN/street_wide_noflare.png|2.2|Depth of field|focus on the near car" \
  "stills/street_lamps.png|2.4|A second render: only what glows|sun, sky and set lamps off" \
  "$FIN/street_wide_nograin.png|2.2|The lens flare is taken from it|streaks from the white-hot points, glow from the rest" \
  "$FIN/street_wide.png|3.0|Film grain|the finished frame"
SEG=T; want "$@" && studio T towers 'The towers' 'six scaffolded towers, low plant and stacks, eight more 3 km off: 44,448 parts, 1,140 lamps'
SEG=T2; want "$@" && steps T2 towers 3.8 'The car goes in' '76 m ahead of the camera, 25 m over the flat' \
  "stills/towers_lit.png|2.0|Light|an orange sky, a sun from the left" \
  "stills/towers_haze.png|2.2|Haze|14 km of it, from 16 m up" \
  "$FIN/towers_wide_noflare.png|2.2|Mist on the flat|three boxes, one inside the other" \
  "$FIN/towers_wide.png|3.0|Flare and grain|the finished frame"
SEG=F; want "$@" && studio F field 'The panel field' 'the land, then rings of panels 13 m apart. Here to 2 km: 68,412 of the 264,110'
SEG=FT; want "$@" && studio FT field_tower 'The tower' '163 m, turned from one profile, lamps at its foot'
SEG=F2; want "$@" && steps F2 field 3.8 'The car goes in' '38 m ahead, 195 m up' \
  "stills/field_lit.png|2.2|Dusk|a red band along the horizon, a dim sky for the panels to mirror" \
  "$FIN/field_wide_noflare.png|2.2|Haze|thin and red, with a ball of it round the tower's foot" \
  "$FIN/field_wide.png|3.0|Flare and grain|the finished frame"
SEG=C; want "$@" && studio C city 'The city, as far as it is built' 'twelve slab towers, low blocks between them, 35,314 lamps'
SEG=C2; want "$@" && ZOOM=960:610:1.9:76 steps C2 city 3.8 'The cars go in' 'two of them, 350 m off' \
  "stills/city_lit.png|2.2|Night|no sun: lamps under where the fog will be" \
  "$FIN/city_wide_noflare.png|2.2|Fog|a deck below the camera, lit from inside" \
  "$FIN/city_wide.png|3.0|Flare|where this shot stands"
SEG=Z1; want "$@" && final Z1 street 'street'
SEG=Z2; want "$@" && final Z2 towers 'towers'
SEG=Z3; want "$@" && final Z3 field 'panel field'
SEG=Z4; want "$@" && final Z4 city 'city (in progress)'

if [ $# -eq 0 ] || [[ " $* " == *" join "* ]]; then      # no arguments, or "join" anywhere among them
  : > $O/list.txt
  for s in A K1 K2 CAR S S2 T T2 F FT F2 C C2 Z1 Z2 Z3 Z4; do echo "file '$s.mp4'" >> $O/list.txt; done
  ffmpeg -v error -y -f concat -safe 0 -i $O/list.txt -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p -movflags +faststart $O/silent.mp4
  if [ -n "$MUSIC" ] && [ -f "$MUSIC" ]; then      # MUSIC=<file>: laid under the picture, faded out with it
    D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $O/silent.mp4)
    ffmpeg -v error -y -i $O/silent.mp4 -i "$MUSIC" -filter_complex "[1:a]aresample=48000,apad,atrim=0:$D,afade=t=out:st=$(awk "BEGIN{print $D-1.6}"):d=1.6[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -movflags +faststart $NAME.mp4
  else
    cp $O/silent.mp4 $NAME.mp4
  fi
  echo "wrote bts/$NAME.mp4 $(ffprobe -v error -show_entries format=duration -of csv=p=0 $NAME.mp4) s"
fi
