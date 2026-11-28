#!/usr/bin/env bash
# opener.sh: an opener for the lift-off clip: a wipe from the scene as it is in Blender and Houdini, underneath, to
# the finished render.  84 frames, 3.5 s, 1920 x 1080, 24 fps, no sound: the shot's frames 160 to
# 243 (the rise into the hover) from the shot's own camera.  It opens on the solid view of the Blender scene with the
# Houdini smoke in it (frames/street_opener_solid, made by render_set.py --clay --solid --solid-fx), and from its
# frame 20 to its frame 60 a wipe crosses from the left, leaving the finished 1080p frames (frames/street_final).
#   street_opener_wipe.mp4        with the label "Blender + Houdini" on the solid side until the wipe reaches it
#   street_opener_wipe_clean.mp4  no text
cd "$(dirname "$0")"; cp -n /c/Windows/Fonts/bahnschrift.ttf opener_font.ttf 2>/dev/null          # any font will do; fonts are not in the repository
P="clip((N-20)/40,0,1)"; E="($P*$P*(3-2*$P))"          # the wipe's place across the frame, eased
WIPE="[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_expr='if(lt(X,W*$E),if(gt(X,W*$E-5)*gt($P,0)*lt($P,1),255,B),A)'"
AL="if(lt(t,0.25),t/0.25,if(lt(t,1.7),1,max(0,(2.0-t)/0.3)))"
LAB="drawtext=fontfile=opener_font.ttf:text='Blender + Houdini':fontsize=54:fontcolor=white:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=w-tw-90:y=h-150:alpha='$AL',drawtext=fontfile=opener_font.ttf:text='the scene in solid view, with the simulation':fontsize=30:fontcolor=white@0.9:shadowcolor=black@0.85:shadowx=2:shadowy=2:x=w-tw-90:y=h-86:alpha='$AL'"
IN=(-framerate 24 -start_number 160 -i frames/street_opener_solid/street_clay_wide_%04d.png -framerate 24 -start_number 160 -i frames/street_final/street_tiers_wide_%04d.png)
OUT=(-frames:v 84 -an -c:v libx264 -pix_fmt yuv420p -crf 14 -preset slow -movflags +faststart)
ffmpeg -v error -y "${IN[@]}" -filter_complex "$WIPE,format=yuv420p[v]" -map "[v]" "${OUT[@]}" street_opener_wipe_clean.mp4 && echo anim/street_opener_wipe_clean.mp4
ffmpeg -v error -y "${IN[@]}" -filter_complex "$WIPE,$LAB,format=yuv420p[v]" -map "[v]" "${OUT[@]}" street_opener_wipe.mp4 && echo anim/street_opener_wipe.mp4
