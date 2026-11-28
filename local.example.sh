# local.example.sh: settings that belong to one machine. Copy to local.sh (not committed) and fill in.
# Sourced by farm_run.sh and by the scripts that need a tool from outside this repository.

# The command that starts your render-farm client, as a bash array. It is called as
#   "${FARM_CLIENT[@]}" run <spec.json> --out <dir> [--only <job name>] [--workers <n>] [--dry]
# FARM_CLIENT=(python /path/to/your_farm_client.py)

# A checkout of AnyWreck (https://github.com/apekshik/anywreck), for spinner/wear.sh.
# ANYWRECK=/path/to/anywreck

# A checkout of AnyScene (https://github.com/apekshik/anyscene), for its farm/pack.py.
# ANYSCENE=/path/to/anyscene

# Blender 5.2, if it is not at the default install path.
# BLENDER="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
