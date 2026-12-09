# Example site configuration for the maintainer tools in this directory (rbuild.sh, rrun.sh, matrix.py, prepush.sh).
# Copy it to ~/.config/orpheus/hosts.sh (or point ORPHEUS_HOSTS_CONF at your copy) and edit it. The scripts name no host and no local path of their own:
# everything below comes from here or from the environment. docs/p3/REMOTE.md "Configuration" explains each variable.

# the local work area: fetched binaries (remote/out), run records, screenshots (orpheus-shots), saves (orpheus-saves), the shipped inputs
export ORPHEUS_WORK="$HOME/orpheus-work"

# ssh aliases (ssh -o BatchMode=yes must work), podman installed, the p4pc-ci image built from ci/Dockerfile (rsetup.sh sets a run host up)
export ORPHEUS_BUILD_HOST=build-host                  # rbuild.sh without --host
export ORPHEUS_BUILD_HOSTS="build-host spare-host"    # rbuild.sh --any-host and matrix.py: the first free one builds
export ORPHEUS_RUN_HOSTS="spare-host build-host"      # rrun.sh without pictures (and under Wine): in this order
export ORPHEUS_PICTURE_HOST=gpu-host                  # rrun.sh when the run needs pictures
export ORPHEUS_FALLBACK_HOST=gpu-host                 # when none of the no-picture hosts is usable (empty: wait)
export ORPHEUS_PREFIXED_HOSTS=spare-host           # hosts that keep every home under ~/orpheus/ (matrix.py and rbuild.sh use it)

# inputs of the P4 RenderWare library and the rwclean pin (docs/p3/RWCLEAN.md): checkouts on this machine, shipped to a host that has no copy
#export P4_LOCAL_GIT=/path/to/Persona4-Decompilation  # the Persona 4 decompilation checkout (a git work tree or bare repository that has the pinned commit)
#export IZ_LOCAL_GIT=/path/to/Izanagi                 # an Izanagi checkout that has the pinned commit
#export IZRWC_REPO=/path/to/Izanagi                   # the same, for the rwclean pin
#export P4_GIT='$HOME/p4/decomp.git'                  # optional bare repositories ON the host that hold those commits ($HOME is the host's)
#export IZ_GIT='$HOME/p4/izanagi.git'

# a host shared with another project: the other project's job makes a build or a run wait. A process (a pgrep -f pattern; write one letter in brackets so that the
# pattern does not match the ssh command line that carries it) and/or lock files (paths or globs, $HOME is the host's) that are held while that job runs.
#export ORPHEUS_BUSY_PGREP='[o]ther_project_runner.py'
#export ORPHEUS_BUSY_LOCKS='/srv/other/lanes/*/check.lock $HOME/other/lanes/*/check.lock'

# per-host limits. Called by rbuild.sh with CONTEXT=build (sets H_PREFIX H_NICE H_IONICE H_GATE) and by rrun.sh with CONTEXT=run
# (sets H_SLOTS H_NICE H_IONICE H_MEM H_CPUS H_CLEAN H_GATE H_NODRAW). The defaults are in those scripts; set only what differs.
orpheus_host_cfg() {
  local host=$1 context=$2
  case $host in
    spare-host)       # shared with another project: idle priorities, everything under ~/orpheus, no job beside the other project's
      if [ "$context" = build ]; then H_PREFIX=orpheus/; H_NICE=19; H_IONICE=1; H_GATE=1
      else H_SLOTS=4; H_NICE=19; H_IONICE=1; H_MEM=2g; H_CPUS=2; H_CLEAN=1; H_NODRAW=1; fi ;;
  esac
}
