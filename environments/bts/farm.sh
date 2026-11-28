#!/usr/bin/env bash
# bts/farm.sh: the making-of's renders on the cloud Blender farm (one GPU worker per job).  The farm client is not in
# this repository: ../../farm_run.sh starts it (see ../../local.example.sh).  FARM_DRY=1 lists the jobs and sends nothing.
# Specs, results and logs stay in bts/farm/, spend goes to bts/farm_spend.log.
#   farm.sh preview <shot> [step]      every <step>th frame (default 12) of bts/studio/<shot>.blend, half size, 24 samples -> bts/preview/<shot>/
#   farm.sh full <shot> [chunk]        every frame, 1920x1080, the samples saved in the file, <chunk> frames a job (default 12) -> bts/frames/<shot>/
#   farm.sh frames <shot> a b          frames a..b only, full quality (to time a shot, or to redo a piece)   -> bts/frames/<shot>/
#   farm.sh clay <set> [spp] [--darkcar]  the frame's camera in grey, the car(s) arriving, 60 frames (--darkcar: the
#                                      car in a darker grey; used for the city, where it is 30 px long) -> bts/frames/clay_<set>/
#   farm.sh stills <set>               the set's steps as stills (see STILLS below), 512 samples               -> bts/stills/
#   farm.sh flat <set> [spp] [scale] [ev]  the frame's camera, own materials, plain light: <set>_flat.png          -> bts/stills/ (scale under 100: bts/preview/flat/)
# Studio shots send their .blend as the bundle; clay and stills send the car (bts/farm_bundle/spinner_baked.blend, the
# packed copy the finals were rendered with) as the bundle and the set .blend from the snapshot bts/src with the scripts.
cd "$(dirname "$0")"; MODE=$1; S=$2; mkdir -p farm
TAG="${MODE}_${S}"; SPEC="farm/spec_$TAG.json"; OUT="farm/out_$TAG"; LOG="farm/last_$TAG.log"
[ -f ../../local.sh ] && . ../../local.sh          # BLENDER, if set there
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
nframes() { "$B" -b studio/$S.blend --python-expr "import bpy; print('NFRAMES', bpy.context.scene.frame_end)" 2>/dev/null | grep NFRAMES | cut -d' ' -f2; }
case $MODE in
  preview) N=$(nframes); ARGS="$N ${3:-12}";;
  full)    N=$(nframes); ARGS="$N ${3:-12}";;
  frames)  ARGS="$3 $4";;
  clay)    ARGS="${3:-32} ${4:-}";;
  stills)  ARGS="";;
  flat)    ARGS="${3:-256} ${4:-100} ${5:-0}";;
  *) sed -n 2,13p "$0"; exit 1;;
esac
node -e '
const fs=require("fs");const [mode,s,...a]=process.argv.slice(1);const jobs=[];let bundle,code,outputs=["*.png"];
const studio=(name,f0,f1,extra)=>({name,args:["{bundle}/"+s+".blend","--python","{code}/render_frames.py","--",String(f0),String(f1),"{out}",...extra]});
if(mode==="preview"){const [n,step]=a.map(Number);bundle=["../studio/"+s+".blend"];code=["../render_frames.py"];
  const fr=[];for(let f=1;f<=n;f+=step)fr.push(f);const per=Math.ceil(fr.length/2);       // two jobs
  for(let i=0;i<fr.length;i+=per){const part=fr.slice(i,i+per);jobs.push(studio(s+"_pv"+i,part[0],part[part.length-1],["--step",String(step),"--spp","24","--scale","50"]));}}
else if(mode==="full"){const [n,chunk]=a.map(Number);bundle=["../studio/"+s+".blend"];code=["../render_frames.py"];
  for(let f=1;f<=n;f+=chunk)jobs.push(studio(s+"_"+String(f).padStart(4,"0"),f,Math.min(f+chunk-1,n),[]));}
else if(mode==="frames"){const [f0,f1]=a.map(Number);bundle=["../studio/"+s+".blend"];code=["../render_frames.py"];jobs.push(studio(s+"_"+f0+"_"+f1,f0,f1,[]));}
else{bundle=["../farm_bundle/spinner_baked.blend"];code=["../shot_stage.py","flare.py=../src/flare.py","spinner_info.json=../src/spinner_info.json",s+".blend=../src/"+s+".blend"];
  const base=["{code}/"+s+".blend","--python","{code}/shot_stage.py","--",s,"wide"],tail=["--spinner","{bundle}/spinner_baked.blend","--out","{out}"];
  if(mode==="clay"){for(let f=1;f<=60;f+=15)jobs.push({name:"clay_"+s+"_"+f,args:[...base,"--clay",...a.slice(1),"--arrive",String(f),String(f+14),"--spp",a[0],...tail]});
    jobs.push({name:"clay_"+s+"_empty",args:[...base,"--clay","--nocar","--stage","clay_empty","--spp",a[0],...tail]});}
  else if(mode==="flat"){jobs.push({name:"flat_"+s,args:[...base,"--flat","--stage","flat","--spp",a[0],"--scale",a[1],"--ev",a[2]+(a[2].includes(".")?"":".0"),...tail]});}
  else{                                                                                   // STILLS: which steps each set is shown in
    const STILLS={street:[["lit",["--nohaze","--nodof"]],["haze",["--nodof"]]],towers:[["lit",["--nohaze"]],["haze",["--nomist"]]],field:[["lit",["--nohaze"]]],city:[["lit",["--nohaze"]]]}[s];
    for(const [name,flags] of STILLS)jobs.push({name:"still_"+s+"_"+name,args:[...base,"--stage",name,...flags,"--spp","512",...tail]});}}
fs.writeFileSync("farm/spec_"+mode+"_"+s+".json",JSON.stringify({bundle,code,defaults:{outputs,timeout_s:2700},jobs},null,1));
console.log(jobs.length+" jobs: "+jobs.map(j=>j.name).join(" "));' "$MODE" "$S" $ARGS
[ -z "$FARM_DRY" ] && rm -rf "$OUT"
for try in 1 2 3; do            # the upload is the part that fails (connection resets); nothing is charged until jobs run
  bash ../../farm_run.sh run "$SPEC" --out "$OUT" --workers ${WORKERS:-16} ${FARM_DRY:+--dry} > "$LOG" 2>&1
  [ -n "$FARM_DRY" ] && { cat "$LOG"; exit 0; }
  grep -q "jobs in" "$LOG" && break; echo "farm run $try did not start jobs: $(grep -E 'Error' "$LOG" | tail -1)"
done
grep -E "uploading|reusing|FAILED|failed|jobs in" "$LOG" | tail -12
case $MODE in
  preview) D=preview/$S;; full|frames) D=frames/$S;; clay) D=frames/clay_$S;; stills) D=stills;; flat) D=stills; [ "${4:-100}" != 100 ] && D=preview/flat;;
esac
mkdir -p $D; [ -d "$OUT" ] && find "$OUT" -name "*.png" -exec mv {} $D/ \;
echo "$(date +%F\ %T) $MODE $S $ARGS: $(grep -o 'about \$[0-9.]*' "$LOG" | tail -1) ($(grep -c '  done ' "$LOG") jobs, $(grep -o 'jobs in [0-9.]* min' "$LOG" | tail -1))" >> farm_spend.log
tail -1 farm_spend.log
