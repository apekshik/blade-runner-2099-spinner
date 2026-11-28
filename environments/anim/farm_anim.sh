#!/usr/bin/env bash
# farm_anim.sh <preview|final> <set> [chunks] [-- extra render_set.py arguments]
#   Renders a shot in motion on the cloud Blender farm, the frames split over <chunks> workers (default 100, the most
#   the farm gave when this was written: wall time matters more than start-up cost.  A cold worker costs about 8 cents
#   of start-up, so 100 workers add up to $8 to a run and bring 432 frames at 1080p back in about ten minutes).
#   The farm client is not in this repository: ../../farm_run.sh starts it (see ../../local.example.sh).
#   FARM_DRY=1 lists the jobs and sends nothing.
#   preview: the wide view at 1280 x 720, 64 samples, PNG frames only        -> anim/frames/<set>_preview/
#   final:   wide and tall at full size, 384 samples, PNG frames and DWAA EXRs -> anim/frames/<set>_final/
#   test:    like preview, for a few frames: give "--frames a:b:step" after the "--"  -> anim/frames/<set>_test/
#   Then: bash anim/clip.sh <set> <preview|final> makes the clip.
# "--views wide" after the "--" renders that view alone (final renders wide and tall otherwise).
# "--jet-views shot,side,below" after the "--" renders the frames once per camera: the shot's own, one level with the
# near car's side, one on the road under it (render_set.py --jet-view; for judging the jets).
# "--looks heat,jets,steam" after the "--" renders the street once per look of the effect (fx.py), each tagged with
# its look's name.
# Its state (spec, results, logs, spend) lives in anim/, apart from the stills' farm.sh.  The spinner bundle is the
# one farm.sh packs (../farm_bundle); run farm.sh once after the spinner is rebuilt.  With "--fx <name>" after the
# "--", the lift-off effect liftoff/vdb/<name> goes along as a second bundle entry (street only).
cd "$(dirname "$0")"; MODE=${1:-preview}; SET=$2; shift 2; CHUNKS=100; EXTRA=()
while [ $# -gt 0 ]; do if [ "$1" = "--" ]; then shift; EXTRA=("$@"); break; fi; CHUNKS=$1; shift; done
OUT=frames/${SET}_$MODE; RES=results_${SET}_$MODE; mkdir -p "$OUT"; rm -rf "$RES"
node -e '
const fs=require("fs");const [mode,set,chunks,...extra]=process.argv.slice(1);
const anim=fs.readFileSync("../anim.py","utf8");const n=+new RegExp("\""+set+"\": dict\\(frames=(\\d+)").exec(anim)[1];
const take=k=>{const i=extra.indexOf(k);if(i<0)return null;const v=extra[i+1];extra.splice(i,2);return v;};
const fx=take("--fx"),range=take("--frames"),looks=(take("--looks")||"").split(",").filter(Boolean),only=take("--views"),jvs=(take("--jet-views")||"").split(",").filter(Boolean);
const jobs=[];const per=Math.ceil(n/chunks);const ranges=[];
const rp=range?range.split(":").map(Number):[1,n];          // a plain a:b range is split over the chunks too
if(rp.length>2)ranges.push(range);else{const n2=rp[1]-rp[0]+1,c=Math.min(chunks,n2);for(let i=0;i<c;i++)ranges.push((rp[0]+Math.floor(i*n2/c))+":"+(rp[0]+Math.floor((i+1)*n2/c)-1));}   // exactly <chunks> jobs, sizes within one frame of each other
for(const r of ranges){
  const views=(only?only.split(","):mode==="final"?["wide","tall"]:["wide"]).map(v=>[v]);
  for(const v of views)for(const look of (looks.length?looks:[null]))for(const jv of (jvs.length?jvs:[null])){
    const args=["{code}/"+set+".blend","--python","{code}/render_set.py","--",set,...v,"--frames",r,"--spinner","{bundle}/spinner_baked.blend","--out","{out}",
      ...(mode==="final"?["--spp","384","--keep-exr"]:["--spp","64","--scale","67"]),...(fx?["--fx","{bundle}/"+fx]:[]),...(look?["--fx-look",look,"--tag",look]:[]),...(jv&&jv!=="shot"?["--jet-view",jv]:[]),...extra];
    jobs.push({name:set+"_"+v[0]+(look?"_"+look:"")+(jv?"_"+jv:"")+"_"+r.replace(/:/g,"-"),args});}}
const bundle=["spinner_baked.blend=../farm_bundle/spinner_baked.blend",...(fx?[fx+"=../liftoff/vdb/"+fx]:[])];
const code=["render_set.py=../render_set.py","flare.py=../flare.py","anim.py=../anim.py","fx.py=../fx.py","spinner_info.json=../../spinner/spinner_info.json",set+".blend=../"+set+".blend"].filter(c=>fs.existsSync(c.split("=")[1]));
fs.writeFileSync("spec_"+set+"_"+mode+".json",JSON.stringify({bundle,code,defaults:{outputs:mode==="final"?["*.png","*.exr"]:["*.png"],timeout_s:2900},jobs},null,1));
console.log(jobs.length+" jobs: "+jobs.map(j=>j.name).join(" "));' "$MODE" "$SET" "$CHUNKS" "${EXTRA[@]}"
LOG=last_${SET}_$MODE.log
for try in 1 2 3; do
  bash ../../farm_run.sh run spec_${SET}_$MODE.json --out "$RES" ${FARM_DRY:+--dry} > "$LOG" 2>&1
  [ -n "$FARM_DRY" ] && { cat "$LOG"; exit 0; }
  grep -q "jobs in" "$LOG" && break; echo "farm run $try did not start jobs: $(grep -E 'Error' "$LOG" | tail -1)"
done
grep -E "uploading|reusing|done |FAILED|failed|jobs in" "$LOG" | tail -30
[ -d "$RES" ] && find "$RES" \( -name "*.png" -o -name "*.exr" \) -exec mv {} "$OUT/" \;
echo "$(date +%F\ %T) $MODE $SET ${EXTRA[*]}: $(grep -o 'about \$[0-9.]*' "$LOG" | tail -1)" >> farm_spend.log
tail -1 farm_spend.log; ls "$OUT" | grep -c "\.png$"
