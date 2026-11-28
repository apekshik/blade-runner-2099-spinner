#!/usr/bin/env bash
# liftoff_farm_pic.sh: the rendered steps of the lift-off shot's picture (liftoff_pic.py: grey, lit, jets) on the farm.
#   bash bts/liftoff_farm_pic.sh <step> <jobs> <a:b> [samples]      -> bts/liftoff/pic/<step>_####.png
# The shot's own camera, light and look, from the copies of the shot's scripts in bts/liftoff/src (made by
# liftoff_farm.sh; this script never refreshes them).  "jets" sends the volume files along (the same bundle as the
# shot's own runs).  Spec, log, results: bts/liftoff/farm/.  Spend: bts/farm_spend.log.  Do not edit while it runs.
# The farm client is started by ../../farm_run.sh (see ../../local.example.sh); FARM_DRY=1 lists the jobs and sends nothing.
cd "$(dirname "$0")"; STEP=$1; JOBS=$2; RANGE=$3; SPP=${4:-384}; TAG=pic_$STEP${5:+_$5}
mkdir -p liftoff/farm liftoff/pic; [ -f liftoff/src/liftoff_pic.py ] || { echo "no snapshot in liftoff/src"; exit 1; }
SPEC=liftoff/farm/spec_$TAG.json; OUT=liftoff/farm/out_$TAG; LOG=liftoff/farm/last_$TAG.log
node -e '
const fs=require("fs");const [tag,step,jobsN,range,spp]=process.argv.slice(1);const fx=step==="jets"||step==="full";
const [a,b]=range.split(":").map(Number);const fr=[];for(let f=a;f<=(b||a);f++)fr.push(f);const n=Math.min(+jobsN,fr.length);const jobs=[];
for(let i=0;i<n;i++){const part=fr.slice(Math.floor(i*fr.length/n),Math.floor((i+1)*fr.length/n));if(!part.length)continue;
  jobs.push({name:tag+"_"+String(part[0]).padStart(4,"0"),args:["{code}/street.blend","--python","{code}/liftoff_pic.py","--",step,"--frames",part[0]+":"+part[part.length-1],"--spp",spp,
    "--spinner","{bundle}/spinner_baked.blend",...(fx?["--fx","{bundle}/smoke_lean"]:[]),"--out","{out}"]});}
const bundle=["spinner_baked.blend=../../../farm_bundle/spinner_baked.blend",...(fx?["smoke_lean=../../../liftoff/vdb/smoke_lean"]:[])];
const code=["render_set.py","flare.py","anim.py","fx.py","street.blend","spinner_info.json","liftoff_pic.py"].map(c=>c+"=../src/"+c);
fs.writeFileSync("liftoff/farm/spec_"+tag+".json",JSON.stringify({bundle,code,defaults:{outputs:[step+"_*.png"],timeout_s:2900},jobs},null,1));
console.log(jobs.length+" jobs, "+fr.length+" frames");' "$TAG" "$STEP" "$JOBS" "$RANGE" "$SPP"
[ -z "$FARM_DRY" ] && rm -rf "$OUT"
for try in 1 2 3; do
  bash ../../farm_run.sh run "$SPEC" --out "$OUT" --workers ${WORKERS:-100} ${FARM_DRY:+--dry} > "$LOG" 2>&1
  [ -n "$FARM_DRY" ] && { cat "$LOG"; exit 0; }
  grep -q "jobs in" "$LOG" && break; echo "farm run $try did not start jobs: $(grep -E 'Error' "$LOG" | tail -1)"
done
grep -E "uploading|reusing|FAILED|failed|jobs in" "$LOG" | tail -8
D=liftoff/pic; [ -n "$5" ] && D=liftoff/pic_$5 && mkdir -p $D
[ -d "$OUT" ] && find "$OUT" -name "${STEP}_*.png" -exec mv {} $D/ \;
echo "$(date +%F\ %T) liftoff $TAG $RANGE spp $SPP: $(grep -o 'about \$[0-9.]*' "$LOG" | tail -1) ($(grep -c '  done ' "$LOG") jobs, $(grep -o 'jobs in [0-9.]* min' "$LOG" | tail -1))" >> farm_spend.log
tail -1 farm_spend.log; ls $D | grep -c "^${STEP}_"
