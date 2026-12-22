#!/bin/bash
# post-hoc arm(s), run after run_all.sh finishes
set -e; D=$1; R=$2; cd "$(dirname "$0")"
while pgrep -f run_all.sh >/dev/null; do sleep 20; done
for A in F6b_student_from_F5; do
  [ -f $R/$A.pt ] || python3 -m physgeo.train arm $A --data $D --out $R
  [ -f $R/eval_$A.json ] || python3 -m physgeo.train eval $A --data $D --out $R
  echo "$(date -u +%FT%TZ) done $A" >> $R/progress.log
done
