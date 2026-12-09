#!/bin/bash
# run.sh TAG BIN ROUTE [rrun.sh args, e.g. -e VAR=VAL --gdb FILE]: one route run through rrun.sh (no pictures: <shared-host> / <build-host>, P4PC_TURBO=2, state log, audio hash),
# the output kept as $DIFFBUILD_EVIDENCE/remote-ub-TAG-ROUTE.out (+ .audio.sha256) for cmp.py / lines.py / ubsan_report.py (docs/p3/bug-classes.md class 22).
# ROUTE is a key of the table below; the fixtures are ORPHEUS_SAVES/<name>.save.tar (docs/p3/INPUT-SCRIPTS.md).
TAG=$1; BIN=$2; ROUTE=$3; shift 3
REPO=${ORPHEUS_REPO:-$(git rev-parse --show-toplevel)}
R=$REPO/tools/p3/routes
EV=${DIFFBUILD_EVIDENCE:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-evidence/diffbuild}
SAVES=${ORPHEUS_SAVES:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-saves}
SHOTS=${ORPHEUS_SHOTS:-${ORPHEUS_WORK:-$HOME/orpheus-work}/orpheus-shots}
mkdir -p "$EV"
SECS=${DIFFBUILD_SECS:-900}
case $ROUTE in
  ng)    SCRIPT=$R/newgame-4-18-exit.route; FIX="" ;;
  fn)    SCRIPT=$R/forced-night-4-30-exit.route; FIX="--save-in $SAVES/tartarus-entrance-4-30.save.tar" ;;
  mono)  SCRIPT=$R/monorail-5-9.route; FIX="--save-in $SAVES/dorm-5-8-evening.save.tar" ;;
  tv)    SCRIPT=$R/tartarus-4-22-visit-exit.route; FIX="--save-in $SAVES/tartarus-entrance-4-22.save.tar" ;;
  tg)    SCRIPT=$R/thebel-grind-5-12.route; FIX="--save-in $SAVES/dorm-5-11-evening-b.save.tar" ;;
  em)    SCRIPT=$R/emperor-eval.route; FIX="--save-in $SAVES/tartarus-entrance-6-6-l10.save.tar" ;;
  mbt)   SCRIPT=$R/monorail-5-9-bt.route; FIX="--save-in $SAVES/dorm-5-8-evening.save.tar" ;;
  gr)    SCRIPT=$R/grind-6-6-chunk0.route; FIX="--save-in $SAVES/dorm-6-6-evening-b.save.tar" ;;
  j1)    SCRIPT=$R/june-6-6-to-emperor.route; FIX="--save-in $SAVES/dorm-6-6-evening.save.tar" ;;
  title) SCRIPT=$R/title-idle.route; FIX="" ;;
  sl69)  SCRIPT=$R/save-lounge-6-9.route; FIX="--save-in $SAVES/tartarus-entrance-6-6-l10.save.tar" ;;
  *) echo "unknown route $ROUTE"; exit 2 ;;
esac
export P4PC_INPUT_STATE_LOG=1 P4PC_TURBO=2 P4PC_INPUT_SCRIPT=$SCRIPT P4PC_AUDIO_DUMP=a.wav
cd "$REPO" || exit 9
bash "$REPO/tools/p3/remote/rrun.sh" -t $SECS -n ub-$TAG-$ROUTE --no-wav --no-pictures --bin $BIN $FIX "$@" > "$EV/run-$TAG-$ROUTE.log" 2>&1
rc=$?
cp "$SHOTS/remote-ub-$TAG-$ROUTE.out" "$EV/" 2>/dev/null
cp "$SHOTS/remote-ub-$TAG-$ROUTE.audio.sha256" "$EV/" 2>/dev/null
echo "ub-run $TAG $ROUTE rc=$rc $(date +%T)"
