#!/bin/bash
# Full test-bed run: champion stand-in, 9 arms, evals. Resumable: skips anything already finished.
set -e
D=${1:-/home/claude/pg_runs/data}; R=${2:-/home/claude/pg_runs/r1}; cd "$(dirname "$0")"
mkdir -p $R
[ -f $R/champion_3k.pt ] || { python3 -m physgeo.train pretrain --data $D --out $R --steps 3000 && mv $R/champion.pt $R/champion_3k.pt && mv $R/champion.train.json $R/champion_3k.train.json; }
[ -f $R/champion.pt ] || python3 -m physgeo.train pretrain_more --data $D --out $R --steps 6000
[ -f $R/eval_champion.json ] || python3 -m physgeo.train eval champion --data $D --out $R
for A in F0_rgb_continue F5_dual_unified_cpu F4_dual_unified_ref F6_student_from_F4 F1_dual_seg F2_dual_pointmap F3_dual_tracks F7_rgb_irbl F0x2_rgb_continue; do
  [ -f $R/$A.pt ] || python3 -m physgeo.train arm $A --data $D --out $R
  [ -f $R/eval_$A.json ] || python3 -m physgeo.train eval $A --data $D --out $R
  echo "$(date -u +%FT%TZ) done $A" >> $R/progress.log
done
echo "$(date -u +%FT%TZ) ALL DONE" >> $R/progress.log
