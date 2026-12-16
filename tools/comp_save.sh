#!/bin/bash
# Commit and push the competition's tape (encrypted by the data/** filter) and readable outputs. Never fails the job.
git config user.name "algo-bot"; git config user.email "algo-bot@users.noreply.github.com"
for p in data/comp results/comp config/comp.json; do [ -e "$p" ] && git add "$p" 2>/dev/null; done   # results/config: private from stage 3 (core save below)
core() { bash tools/core.sh save "comp: ${1:-update}"; }   # mirror to the private core (no-op when not linked)
git diff --cached --quiet && { core "$@"; exit 0; }
git commit -qm "comp: ${1:-update} $(TZ=Asia/Kolkata date +%H:%M)"
for i in 1 2 3 4 5; do git pull --rebase -X theirs -q && git push -q && { core "$@"; exit 0; }; git rebase --abort 2>/dev/null; sleep $((RANDOM % 10 + 3)); done
echo "push failed"; core "$@"
