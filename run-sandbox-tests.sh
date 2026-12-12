#!/usr/bin/env bash
# Run every flow as an integration test against a sandbox project: `showrun check` per flow,
# unique app names per run, cleanup inside each flow. Exit code 1 if any flow fails.
#
#   ./run-sandbox-tests.sh -p <sandbox-project> [-s <suffix>] [-a] [-r <dir>] [flow-id ...]
#
#   -p  sandbox project (required; must already exist; never the platform's own project)
#   -s  suffix for app names and domain labels (default: a timestamp)
#   -a  "alternate" value set: different app/instance/label names, to prove the flows are fully
#       parameterised (run once without -a and once with it)
#   -r  also write machine-readable results to <dir> (long form --results <dir>): <flow>.xml (JUnit,
#       one testcase per step), <flow>.json and run.json, scrubbed like recordings (tools/results.py)
#   flow-id  run only these flows (e.g. 01-first-deploy 07-domains); default: all runnable flows
#
# Environment:
#   C2A_TOKEN        optional: run with a throwaway HOME holding this token (CI). Without it the
#                    caller's own `c2a login` session is used.
#   C2A_BIN_DIR      directory holding the c2a to test (default: ~/.local/bin if it has c2a)
#   GITHUB_TOKEN + C2A_FLOW_PRIVATE_REPO + C2A_FLOW_GIT_USER   enable 03-private-repo
#   POSTGRES_HOST/PORT/DB/USER/PASSWORD                         enable 05-daari-postgres
#
# Safety: KUBECONFIG is pointed at /dev/null for the whole run. Some CLI 0.4.2 commands fall back to
# kubectl (runtime env vars, project delete); with no kubeconfig they can't touch a cluster.
set -uo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
project="" suffix="$(date +%m%d%H%M%S)" alt=0 results=""
args=()
while [ $# -gt 0 ]; do  # --results <dir> is the long form of -r
  case $1 in --results) results=${2:-}; shift 2 || { echo "--results needs a directory"; exit 2; };;
             --results=*) results=${1#--results=}; shift;;
             *) args+=("$1"); shift;; esac
done
set -- ${args[@]+"${args[@]}"}
while getopts "p:s:ar:" o; do
  case $o in p) project=$OPTARG;; s) suffix=$OPTARG;; a) alt=1;; r) results=$OPTARG;; *) sed -n '2,24p' "$0"; exit 2;; esac
done
shift $((OPTIND - 1))
[ -n "$project" ] || { echo "need -p <sandbox project>"; exit 2; }
case "$(echo "$project" | tr '[:upper:]' '[:lower:]')" in
  control|default|kube-system) echo "refusing to run against platform project '$project'"; exit 2;;
esac

export KUBECONFIG=/dev/null COLUMNS=100
bindir="${C2A_BIN_DIR:-}"
[ -z "$bindir" ] && [ -x "$HOME/.local/bin/c2a" ] && bindir="$HOME/.local/bin"
[ -n "$bindir" ] && export PATH="$bindir:$PATH"
command -v c2a >/dev/null || { echo "c2a not found"; exit 2; }
command -v showrun >/dev/null || { echo "showrun not found (pip install 'showrun-cli>=0.2')"; exit 2; }
showrun version | grep -Eq '^0\.(0|1)\.' && { echo "the flows need showrun 0.2 or newer"; exit 2; }
if [ -n "$results" ]; then
  # tools/results.py needs the Python that has showrun installed (pipx, venv or system).
  srpy="${SHOWRUN_PYTHON:-$(sed -n '1s/^#! *//p' "$(command -v showrun)" | cut -d' ' -f1)}"
  "${srpy:-python3}" -c 'import showrun' 2>/dev/null || srpy=python3
  "$srpy" -c 'import showrun' 2>/dev/null || { echo "can't find the Python that has showrun (set SHOWRUN_PYTHON)"; exit 2; }
  mkdir -p "$results" && results="$(cd "$results" && pwd)" || { echo "can't write to $results"; exit 2; }
  rm -f "$results"/[0-9][0-9]-*.xml "$results"/[0-9][0-9]-*.json "$results"/run.json
  started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
fi

if [ -n "${C2A_TOKEN:-}" ]; then
  export HOME="$(mktemp -d /tmp/c2a-flowtests-XXXXXX)"
  mkdir -p "$HOME/.c2a"
  printf '{"access_token": "%s"}\n' "$C2A_TOKEN" > "$HOME/.c2a/credentials.json"
  chmod 600 "$HOME/.c2a/credentials.json"
fi

prev_project="$(c2a status 2>/dev/null | sed -n 's/^Active Project: \(.*\) (.*)$/\1/p')"
c2a project use "$project" >/dev/null
status_out="$(c2a status 2>&1)"
grep -qF "Active Project: $project (" <<<"$status_out" || { echo "could not select project '$project'"; exit 2; }

s="$suffix"; [ $alt = 1 ] && s="alt$suffix"
vars() {  # per-flow -v arguments
  case $1 in
    01-first-deploy)   echo "-v app=first-$s";;
    02-day2-ops)       echo "-v app=day2-$s";;
    03-private-repo)   echo "-v app=priv-$s -v git_secret=gh-$s -v repo=${C2A_FLOW_PRIVATE_REPO:-} -v git_user=${C2A_FLOW_GIT_USER:-git}";;
    04-daari-llm)      echo "-v app=chat-$s";;  # reuses one LLM instance: CLI 0.4.2 can't delete instances
    05-daari-postgres) echo "-v app=pg-$s -v db_secret=db-$s";;
    07-domains)        echo "-v app=dom-$s -v label=sr-$s";;
    08-mcp)            if [ $alt = 1 ]; then echo "-v claude_home=/tmp/c2a-mcp-$s"; fi;;
  esac
}
runnable() {
  case $1 in
    03-private-repo)   [ -n "${GITHUB_TOKEN:-}" ] && [ -n "${C2A_FLOW_PRIVATE_REPO:-}" ];;
    05-daari-postgres) [ -n "${POSTGRES_HOST:-}" ] && [ -n "${POSTGRES_PASSWORD:-}" ];;
    06-daari-llm-byo)  false;;  # planned: preview only
    *) true;;
  esac
}

flows=("$@")
[ ${#flows[@]} -eq 0 ] && flows=($(cd "$here" && ls -d [0-9][0-9]-*/ | tr -d /))
fail=0; summary=(); skips=()
for f in "${flows[@]}"; do
  if ! runnable "$f"; then summary+=("SKIP $f (needs inputs or planned)"); skips+=(--skip "$f=needs inputs or planned"); continue; fi
  echo "=== $f  (project=$project suffix=$s)"
  if [ -n "$results" ]; then
    # shellcheck disable=SC2046
    run=("$srpy" "$here/tools/results.py" run "$here/$f/flow.yaml" --flow-id "$f" --out "$results" -x -v project="$project" $(vars "$f"))
  else
    # shellcheck disable=SC2046
    run=(showrun check -x "$here/$f/flow.yaml" -v project="$project" $(vars "$f"))
  fi
  if "${run[@]}"; then
    summary+=("PASS $f")
  else
    summary+=("FAIL $f"); fail=1
  fi
done

[ -n "$prev_project" ] && [ "$prev_project" != "$project" ] && c2a project use "$prev_project" >/dev/null 2>&1
echo; printf '%s\n' "${summary[@]}"
if [ -n "$results" ]; then
  "$srpy" "$here/tools/results.py" summary --out "$results" --project "$project" --suffix "$s" \
    --started "$started" ${skips[@]+"${skips[@]}"} && echo "results: $results/run.json and one .xml per flow"
fi
exit $fail
