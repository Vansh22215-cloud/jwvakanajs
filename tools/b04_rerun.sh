#!/usr/bin/env bash
# Audit B04/B11 re-run (owner-approved 14 Dec): one study under ATLAS_ANCHOR=entry (IV known at entry).
# Its outputs are copied to results/atlas_v2/b04/; the registered (pre-audit) result files are restored untouched.
#   tools/b04_rerun.sh h014|h019|h020|h024|h025|h026
set -euo pipefail
h="${1:-}"
case "$h" in h014) mod=trend_options ;; h019|h020|h024|h025|h026) mod=$h ;; *) echo "usage: $0 h014|h019|h020|h024|h025|h026"; exit 1 ;; esac
export ATLAS_ANCHOR=entry
rc=0
timeout 280m python -m "algo.atlas.research.$mod" || rc=$?
mkdir -p results/atlas_v2/b04
git status --porcelain --untracked-files=all -- results/atlas_v2 | while read -r st f; do
  case "$f" in results/atlas_v2/b04/*) continue ;; esac
  [ -f "$f" ] && cp "$f" "results/atlas_v2/b04/$(basename "$f")"
done
git checkout -- results/atlas_v2
git clean -fq -e b04 -- results/atlas_v2
exit $rc
