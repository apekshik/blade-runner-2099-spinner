#!/usr/bin/env bash
# farm.sh [bake|stills|all]: texture bakes (one job per group) and final stills on the cloud Blender farm
# (Blender 5.2, RTX 5090 workers), through ../farm_run.sh: the farm client is set in ../local.sh.  Packs spinner.blend first
# with AnyScene's farm/pack.py (https://github.com/apekshik/anyscene, a sibling checkout or ANYSCENE in ../local.sh).
# Bakes land in textures/baked/, stills in renders/final/.
cd "$(dirname "$0")"; WHAT=${1:-all}; [ -f ../local.sh ] && . ../local.sh
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
mkdir -p farm_bundle textures/baked renders/final
"$B" -b spinner.blend --python "${ANYSCENE:-../../anyscene}/farm/pack.py" -- "$(pwd -W)/farm_bundle/spinner.blend" 2>&1 | grep -E "^pack:|Error"
node -e '
const fs=require("fs");const what=process.argv[1];const jobs=[];
const size={body:4096,interior:4096,cabin_fit:4096,seats:2048,screens:2048,lever_L:2048,lever_R:2048,door_L:2048,door_R:2048,pod_L:2048,pod_R:2048,body_glass:2048};
const info=JSON.parse(fs.readFileSync("spinner_info.json","utf8"));
if(what!=="stills") for(const g of Object.keys(info.groups)){ if(g==="lights") continue;
  jobs.push({name:"bake_"+g,args:["{bundle}/spinner.blend","--python","{code}/bake.py","--",g,"--size",String(size[g]||1024),"--spp","32","--out","{out}"]});}
const R=(name,views,extra)=>jobs.push({name,args:["{bundle}/spinner.blend","--python","{code}/render_spinner.py","--","color",...views,"--res","1920","--spp","384","--out","{out}",...(extra||[])]});
if(what!=="bake"){ R("still_closed",["ref1","ref2","ref3","ref4","ref5","rear"]); R("still_closeups",["tail","gear","cowl","sill","doorh","podh"]); R("still_pods",["pod","podin","prop","film","front","engine"]);
  R("still_open",["ref6","ref8","ref7"],["--open","1"]); R("still_cabin",["pilot","passenger","console","monitor","aft","through"]);
  R("still_fit1",["stickL","stickR","sidecon","quadrant","switches","wheels"]); R("still_fit2",["overhead","doorin","pedals","dashp","seat","seatfit"]); }
fs.writeFileSync("farm_spec.json",JSON.stringify({bundle:["farm_bundle/spinner.blend"],code:["bake.py","render_spinner.py"],defaults:{outputs:["*.png"],timeout_s:2700},jobs},null,1));
console.log(jobs.length+" jobs");' "$WHAT"
rm -rf farm_results
bash ../farm_run.sh run farm_spec.json --out farm_results ${ONLY:+--only $ONLY} 2>&1 | tee farm_last.log | tail -40
find farm_results -path "*bake_*" -name "*.png" -exec cp {} textures/baked/ \;
find farm_results -path "*still_*" -name "*.png" -exec cp {} renders/final/ \;
echo "baked maps: $(ls textures/baked | wc -l)   stills: $(ls renders/final | wc -l)"
