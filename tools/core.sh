#!/bin/bash
# tools/core.sh - link a public workflow checkout with the PRIVATE core repo (stage 2 of the two-repo plan, 15 Dec 2026).
#
#   bash tools/core.sh pull         after actions/checkout. Shallow, blob-less, sparse clone of the private repo into
#                                   $CORE_DIR. Dirs listed in $CORE_OVERLAY (e.g. "algo tests") are copied over the public
#                                   checkout; empty (the default) = shadow mode: nothing is overlaid, public code runs.
#                                   No token or a failed clone -> public code runs. Never fails the job.
#   bash tools/core.sh save [msg]   after the public save step. Copies the results/ and config/ files this run changed
#                                   (public HEAD since `pull`, plus uncommitted ones) into the private clone, commits and
#                                   pushes with retry. Never fails the job.
#
# Env: CORE_TOKEN (secret, read+write on the private repo), CORE_REPO (default the private repo URL),
#      CORE_DIR (default $RUNNER_TEMP/core), CORE_OVERLAY, CORE_PATHS (default "results config").
# The token is sent as an HTTP header in the clone's own .git/config, never in a URL or the log.
set -u
CORE_REPO=${CORE_REPO:-https://github.com/Vansh22215-cloud/waste_of_time.git}
CORE_DIR=${CORE_DIR:-${RUNNER_TEMP:-/tmp}/core}
CORE_OVERLAY=${CORE_OVERLAY:-}
CORE_PATHS=${CORE_PATHS:-results config}
WS=$(pwd)

say() { echo "core: $*"; }
# every git call to the private repo sends exactly ONE auth header (two headers -> HTTP 400); actions/checkout's own
# GITHUB_TOKEN header is reset. The header lives in the runner-temp clone only (.git/core_auth), never in a URL or log.
gc() { local H; H=$(cat "$CORE_DIR/.git/core_auth" 2>/dev/null)
       git -C "$CORE_DIR" -c http.extraheader= -c "http.https://github.com/.extraheader=" \
           -c "http.https://github.com/.extraheader=$H" "$@"; }

pull() {
  if [ -z "${CORE_TOKEN:-}" ]; then say "no CORE_TOKEN - public code"; return 0; fi
  rm -rf "$CORE_DIR"
  local auth; auth=$(printf 'x-access-token:%s' "$CORE_TOKEN" | base64 | tr -d '\n')
  local err
  # clone from outside the workspace and reset inherited headers: actions/checkout's own GITHUB_TOKEN header
  # (http.https://github.com/.extraheader) must not be sent instead of CORE_TOKEN
  local H="AUTHORIZATION: basic $auth"
  if ! err=$(cd / && git -c http.extraheader= -c "http.https://github.com/.extraheader=" \
        -c "http.https://github.com/.extraheader=$H" clone -q --depth 1 --filter=blob:none --sparse \
        "$CORE_REPO" "$CORE_DIR" 2>&1); then
    err=${err//"$auth"/***}; err=${err//"$CORE_TOKEN"/***}; err=$(printf '%s' "$err" | head -3 | tr '\n' ' ')
    say "clone failed - public code ($err)"; rm -rf "$CORE_DIR"; return 0
  fi
  (umask 077; printf '%s' "$H" > "$CORE_DIR/.git/core_auth")
  git -C "$CORE_DIR" config user.name "algo-bot"; git -C "$CORE_DIR" config user.email "algo-bot@users.noreply.github.com"
  git -C "$WS" rev-parse HEAD > "$CORE_DIR/.git/core_base"
  if [ -n "$CORE_OVERLAY" ]; then
    # shellcheck disable=SC2086
    gc sparse-checkout set $CORE_OVERLAY 2>/dev/null || { say "sparse checkout failed - public code"; return 0; }
    for d in $CORE_OVERLAY; do
      [ -d "$CORE_DIR/$d" ] && mkdir -p "$WS/$d" && cp -a "$CORE_DIR/$d/." "$WS/$d/"
    done
    say "overlay $CORE_OVERLAY from $(git -C "$CORE_DIR" rev-parse --short HEAD)"
  else
    say "linked $(git -C "$CORE_DIR" rev-parse --short HEAD) (shadow mode, public code)"
  fi
}

changed_files() {
  local base; base=$(cat "$CORE_DIR/.git/core_base" 2>/dev/null)
  # shellcheck disable=SC2086
  {
    [ -n "$base" ] && git -C "$WS" diff --name-only "$base" HEAD -- $CORE_PATHS 2>/dev/null
    git -C "$WS" status --porcelain --untracked-files=all -- $CORE_PATHS 2>/dev/null | cut -c4-
  } | sort -u | while read -r f; do [ -f "$WS/$f" ] && echo "$f"; done
}

save() {
  [ -d "$CORE_DIR/.git" ] || { say "not linked - nothing saved"; return 0; }
  local msg=${1:-update} files n
  files=$(changed_files)
  [ -z "$files" ] && { say "nothing to save"; return 0; }
  n=0
  while read -r f; do
    mkdir -p "$CORE_DIR/$(dirname "$f")" && cp -p "$WS/$f" "$CORE_DIR/$f" && n=$((n + 1))
  done <<< "$files"
  echo "$files" | xargs -d '\n' git -C "$CORE_DIR" add --sparse -- 2>/dev/null
  if git -C "$CORE_DIR" diff --cached --quiet; then say "no change ($n files identical)"; return 0; fi
  git -C "$CORE_DIR" commit -qm "$msg $(TZ=Asia/Kolkata date +%H:%M)" || { say "commit failed"; return 0; }
  local err=""
  for i in 1 2 3 4 5; do
    if err=$(gc pull --rebase -X theirs -q 2>&1) && err=$(gc push -q 2>&1); then
      say "saved $n files"; return 0
    fi
    git -C "$CORE_DIR" rebase --abort 2>/dev/null
    sleep $((RANDOM % 10 + 3))
  done
  err=$(printf '%s' "$err" | grep -v -i "authorization" | head -3 | tr '\n' ' ')
  say "push failed ($err)"; return 0
}

case "${1:-}" in
  pull) pull ;;
  save) shift; save "$@" ;;
  *) echo "usage: core.sh pull | save [msg]"; exit 2 ;;
esac
exit 0
