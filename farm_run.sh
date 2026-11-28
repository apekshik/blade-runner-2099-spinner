#!/usr/bin/env bash
# farm_run.sh <arguments for the farm client>: the one place that starts a render-farm client.
#
# The farm scripts in this repository (spinner/farm.sh, environments/farm.sh and the others) write a JSON spec of
# independent headless Blender jobs, each "blender -b <args>" on its own GPU worker (see PIPELINE.md), and hand it to
# a farm client through this script:
#
#     farm_run.sh run <spec.json> --out <dir> [--only <job name>] [--workers <n>] [--dry]
#
# The client and its credentials are not part of this repository. To use your own, copy local.example.sh to local.sh
# (local.sh is not committed) and set FARM_CLIENT there to the command that starts it, as a bash array. Without one,
# run the jobs in the spec yourself: each is one Blender command line.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -f "$here/local.sh" ] && . "$here/local.sh"
if [ "${#FARM_CLIENT[@]}" -eq 0 ]; then
  echo "farm_run.sh: no farm client is set. Copy local.example.sh to local.sh and set FARM_CLIENT (see farm_run.sh)." >&2
  exit 2
fi
exec "${FARM_CLIENT[@]}" "$@"
