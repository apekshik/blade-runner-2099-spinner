#!/usr/bin/env bash
# farm.sh <test|final> <set> [set ...] [-- extra render_set.py arguments]
#   Renders sets on the cloud Blender farm (Blender 5.2, one GPU worker per job).  The farm client is not in this
#   repository: ../farm_run.sh starts it (see ../local.example.sh).  FARM_DRY=1 lists the jobs and sends nothing.
#   test:  one job per set, its views at full size and 64 samples, into renders/test/ (half size hides the lamps'
#          LEDs, so the flare cannot be judged on it)
#   final: one job per set and view, full size (1920x1080 and 1080x1920), 512 samples, into renders/final/
# The bundle is the spinner alone (159 MB, uploaded once and reused until the spinner changes); the set .blend files
# are small and change often, so they travel with the scripts (64 MB limit on those).
# The spinner is re-packed from ../spinner/spinner_baked.blend every time (its textures are outside that file), so
# a rebuilt spinner is what gets rendered.  Nothing is written inside ../spinner.  Spend is appended to farm_spend.log.
cd "$(dirname "$0")"; MODE=${1:-test}; shift; SETS=(); EXTRA=()
while [ $# -gt 0 ]; do if [ "$1" = "--" ]; then shift; EXTRA=("$@"); break; fi; SETS+=("$1"); shift; done
[ -f ../local.sh ] && . ../local.sh          # ANYSCENE (a checkout of AnyScene, for its farm/pack.py) and, if set, BLENDER
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
: "${ANYSCENE:?set ANYSCENE in ../local.sh (see ../local.example.sh)}"
mkdir -p farm_bundle renders/$MODE
"$B" -b ../spinner/spinner_baked.blend --python "$ANYSCENE/farm/pack.py" -- "$(pwd -W)/farm_bundle/spinner_baked.blend" 2>&1 | grep -E "^pack:|Error"
rm -f farm_bundle/*.blend1
node -e '
const fs=require("fs");const [mode,sets,extra]=[process.argv[1],process.argv[2].split(","),process.argv.slice(3)];const jobs=[];
for(const s of sets){
  const base=["{code}/"+s+".blend","--python","{code}/render_set.py","--",s];
  const tail=["--spinner","{bundle}/spinner_baked.blend","--out","{out}",...extra];
  if(mode==="test") jobs.push({name:s+"_test",args:[...base,"wide","tall","--spp","64",...tail]});
  else for(const v of (s==="city"?["wide"]:["wide","tall"])) jobs.push({name:s+"_"+v,args:[...base,v,"--spp","512",...tail]});
}
const bundle=["farm_bundle/spinner_baked.blend"];
const code=["render_set.py","flare.py","spinner_info.json=../spinner/spinner_info.json",...sets.map(s=>s+".blend")];
fs.writeFileSync("farm_spec.json",JSON.stringify({bundle,code,defaults:{outputs:["*.png","*.exr"],timeout_s:2700},jobs},null,1));
console.log(jobs.length+" jobs: "+jobs.map(j=>j.name).join(" "));' "$MODE" "$(IFS=,; echo "${SETS[*]}")" "${EXTRA[@]}"
rm -rf farm_results
for try in 1 2 3; do            # the upload is the part that fails (connection resets); nothing is charged until jobs run
  bash ../farm_run.sh run farm_spec.json --out farm_results ${FARM_DRY:+--dry} > farm_last.log 2>&1
  [ -n "$FARM_DRY" ] && { cat farm_last.log; exit 0; }
  grep -q "jobs in" farm_last.log && break; echo "farm run $try did not start jobs: $(grep -E 'Error' farm_last.log | tail -1)"
done
grep -E "uploading|reusing|done |FAILED|failed|jobs in" farm_last.log | tail -30
[ -d farm_results ] && find farm_results \( -name "*.png" -o -name "*.exr" \) -exec cp {} renders/$MODE/ \;
echo "$(date +%F\ %T) $MODE ${SETS[*]}: $(grep -o 'about \$[0-9.]*' farm_last.log | tail -1)" >> farm_spend.log
tail -1 farm_spend.log
