#!/bin/bash
# tools/core.sh - link a public workflow checkout with the PRIVATE core repo (two-repo plan; stage 3 from 16 Dec 2026).
#
# Stage 3: the public repo holds only the workflows, tools/ and the encrypted data/. The strategy code, tests, config
# and results live in the private repo and are overlaid onto the public checkout for each run.
#
#   bash tools/core.sh pull         after actions/checkout. Shallow, blob-less, sparse clone of the private repo into
#                                   $CORE_DIR; the dirs in $CORE_OVERLAY (default "algo tests config results") are
#                                   copied over the public checkout, and every overlaid dir the public repo no longer
#                                   tracks is hidden from public git (.git/info/exclude), so it can never be committed
#                                   to the public repo. CORE_OVERLAY=none = shadow mode (nothing overlaid).
#                                   No token or a failed clone: public code runs if the checkout has it (algo/);
#                                   otherwise the job FAILS here (exit 1), because there is no code to run.
#   bash tools/core.sh save [msg]   copies the files under $CORE_PATHS (default "results config") that this run wrote
#                                   (changed in public git since `pull`, or modified on disk since the last pull/save)
#                                   into the private clone, commits and pushes with retry; then copies back into the
#                                   checkout every overlaid file that OTHER jobs (or Claude) pushed meanwhile, so a
#                                   long-running job sees new decisions and code. Never fails the job.
#
# Env: CORE_TOKEN (secret, read+write on the private repo), CORE_REPO (default the private repo URL),
#      CORE_DIR (default $RUNNER_TEMP/core), CORE_OVERLAY, CORE_PATHS (default "results config").
# The token is sent as an HTTP header in the clone's own .git/config, never in a URL or the log.
set -u
CORE_REPO=${CORE_REPO:-https://github.com/Vansh22215-cloud/waste_of_time.git}
CORE_DIR=${CORE_DIR:-${RUNNER_TEMP:-/tmp}/core}
CORE_OVERLAY=${CORE_OVERLAY:-algo tests config results}
[ "$CORE_OVERLAY" = none ] && CORE_OVERLAY=""
CORE_PATHS=${CORE_PATHS:-results config}
WS=$(pwd)
MARK="$CORE_DIR/.git/core_mark"

say() { echo "core: $*"; }
# every git call to the private repo sends exactly ONE auth header (two headers -> HTTP 400); actions/checkout's own
# GITHUB_TOKEN header is reset. The header lives in the runner-temp clone only (.git/core_auth), never in a URL or log.
gc() { local H; H=$(cat "$CORE_DIR/.git/core_auth" 2>/dev/null)
       git -C "$CORE_DIR" -c http.extraheader= -c "http.https://github.com/.extraheader=" \
           -c "http.https://github.com/.extraheader=$H" "$@"; }

no_core() {   # $1 = reason. Public code still in the checkout -> run it; none -> fail the job loudly.
  if compgen -G "$WS/algo/*.py" > /dev/null; then say "$1 - public code"; return 0; fi
  say "$1 - and the public repo has no code (stage 3): cannot run"
  echo "::error::private core not available ($1); check the CORE_TOKEN secret (expiry) and repo access"
  return 1
}

pull() {
  if [ -z "${CORE_TOKEN:-}" ]; then no_core "no CORE_TOKEN"; return; fi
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
    rm -rf "$CORE_DIR"; no_core "clone failed ($err)"; return
  fi
  (umask 077; printf '%s' "$H" > "$CORE_DIR/.git/core_auth")
  git -C "$CORE_DIR" config user.name "algo-bot"; git -C "$CORE_DIR" config user.email "algo-bot@users.noreply.github.com"
  git -C "$WS" rev-parse HEAD > "$CORE_DIR/.git/core_base" 2>/dev/null
  if [ -n "$CORE_OVERLAY" ]; then
    # shellcheck disable=SC2086
    gc sparse-checkout set $CORE_OVERLAY 2>/dev/null || { rm -rf "$CORE_DIR"; no_core "sparse checkout failed"; return; }
    local hidden=""
    for d in $CORE_OVERLAY; do
      [ -d "$CORE_DIR/$d" ] && mkdir -p "$WS/$d" && cp -a "$CORE_DIR/$d/." "$WS/$d/"
      if [ -d "$WS/.git" ] && [ -z "$(git -C "$WS" ls-files -- "$d" | head -1)" ]; then   # not tracked publicly
        grep -qxF "/$d/" "$WS/.git/info/exclude" 2>/dev/null || { mkdir -p "$WS/.git/info"; echo "/$d/" >> "$WS/.git/info/exclude"; }
        hidden="$hidden $d"
      fi
    done
    touch "$MARK"
    say "overlay $CORE_OVERLAY from $(git -C "$CORE_DIR" rev-parse --short HEAD)${hidden:+ (private:$hidden)}"
  else
    touch "$MARK"
    say "linked $(git -C "$CORE_DIR" rev-parse --short HEAD) (shadow mode, public code)"
  fi
}

changed_files() {   # $1 = the mark of the previous pull/save
  local base; base=$(cat "$CORE_DIR/.git/core_base" 2>/dev/null)
  # shellcheck disable=SC2086
  {
    [ -n "$base" ] && git -C "$WS" diff --name-only "$base" HEAD -- $CORE_PATHS 2>/dev/null
    git -C "$WS" status --porcelain --untracked-files=all -- $CORE_PATHS 2>/dev/null | cut -c4-
    for p in $CORE_PATHS; do [ -e "$WS/$p" ] && (cd "$WS" && find "$p" -type f -newer "$1" 2>/dev/null); done
  } | sort -u | while read -r f; do [ -f "$WS/$f" ] && echo "$f"; done
}

sync_back() {   # $1 = private HEAD before our pull: copy files others changed since then into the checkout
  local h0=$1 h1 f n=0
  h1=$(git -C "$CORE_DIR" rev-parse HEAD)
  [ -z "$h0" ] || [ "$h0" = "$h1" ] && return 0
  local dirs="${CORE_OVERLAY:-$CORE_PATHS}"
  # shellcheck disable=SC2086
  while read -r f; do
    [ -n "$f" ] || continue
    if git -C "$CORE_DIR" cat-file -e "$h1:$f" 2>/dev/null; then
      mkdir -p "$WS/$(dirname "$f")" && gc show "$h1:$f" > "$WS/$f" && n=$((n + 1))
    fi
  done < <(git -C "$CORE_DIR" diff --name-only "$h0" "$h1" -- $dirs 2>/dev/null)
  [ "$n" -gt 0 ] && say "updated $n files from other jobs"
  return 0
}

save() {
  [ -d "$CORE_DIR/.git" ] || { say "not linked - nothing saved"; return 0; }
  local msg=${1:-update} files n h0 err=""
  touch "$MARK.new"
  files=$(changed_files "$MARK")
  mv -f "$MARK.new" "$MARK"
  h0=$(git -C "$CORE_DIR" rev-parse HEAD)
  n=0
  if [ -n "$files" ]; then
    while read -r f; do
      mkdir -p "$CORE_DIR/$(dirname "$f")" && cp -p "$WS/$f" "$CORE_DIR/$f" && n=$((n + 1))
    done <<< "$files"
    echo "$files" | xargs -d '\n' git -C "$CORE_DIR" add --sparse -- 2>/dev/null
  fi
  if [ -z "$files" ] || git -C "$CORE_DIR" diff --cached --quiet; then
    [ -z "$files" ] && say "nothing to save" || say "no change ($n files identical)"
    gc pull --rebase -X theirs -q >/dev/null 2>&1 && sync_back "$h0"
    return 0
  fi
  git -C "$CORE_DIR" commit -qm "$msg $(TZ=Asia/Kolkata date +%H:%M)" || { say "commit failed"; return 0; }
  for i in 1 2 3 4 5; do
    if err=$(gc pull --rebase -X theirs -q 2>&1) && err=$(gc push -q 2>&1); then
      say "saved $n files"; sync_back "$h0"; return 0
    fi
    git -C "$CORE_DIR" rebase --abort 2>/dev/null
    sleep $((RANDOM % 10 + 3))
  done
  err=$(printf '%s' "$err" | grep -v -i "authorization" | head -3 | tr '\n' ' ')
  say "push failed ($err)"; return 0
}

case "${1:-}" in
  pull) pull || exit 1 ;;
  save) shift; save "$@" ;;
  *) echo "usage: core.sh pull | save [msg]"; exit 2 ;;
esac
exit 0
