#!/usr/bin/env bash
set -euo pipefail
binary=$1
model=$2
shift 2
# The caller creates a fresh network namespace before invoking this script.
[[ $(ip -o link show | wc -l) == 1 ]]
[[ $(ip -o link show | cut -d: -f2 | tr -d " ") == lo ]]
[[ $(ip route show | wc -l) == 0 ]]
export LD_LIBRARY_PATH="$(dirname "$binary")"
context=8192
extra_args=()
if [[ ${UC_EXPERIMENT_MODEL:-qwen} == gemma ]]; then
  context=4096
  extra_args+=(--alias local)
fi
"$binary" --host 127.0.0.1 --port 8080 --model "$model" --ctx-size "$context" --threads 4 --parallel 1 --n-gpu-layers 0 --jinja --chat-template-kwargs '{"enable_thinking":false}' "${extra_args[@]}" >/dev/null 2>&1 &
server=$!
cleanup() {
  if [[ ${UC_EXPERIMENT_MODEL:-qwen} == gemma && -r /proc/$server/status ]]; then
    awk '/^VmHWM:/ {print "MODEL_PEAK_RSS_KIB " $2}' "/proc/$server/status" || true
  fi
  kill "$server" 2>/dev/null || true
}
trap cleanup EXIT
ready=0
for _ in $(seq 1 120); do
  if curl --noproxy '*' -fsS http://127.0.0.1:8080/health >/dev/null 2>&1; then
    ready=1
    break
  fi
  kill -0 "$server" 2>/dev/null || { echo 'local_model_start_failed'; exit 1; }
  sleep 1
done
[[ $ready == 1 ]] || { echo 'local_model_not_ready'; exit 1; }
echo 'Local inference ready; network namespace contains loopback only.'
if [[ ${1:-} == --prompt-diagnostic ]]; then
  shift
  python3 -m evaluation.objective19.run "$@"
elif [[ ${1:-} == --other-study ]]; then
  shift
  py=$1
  shift
  PGHOST=/tmp/uc-est01-pg PGUSER=postgres PGPASSWORD=local_test_only PGDATABASE=uc_test "$py" -m evaluation.objective18.run "$@"
elif [[ ${1:-} == --privacy-redaction ]]; then
  shift
  python3 -m evaluation.objective26.run "$@"
elif [[ ${1:-} == --privacy-projection ]]; then
  shift
  python3 -m evaluation.objective24.run "$@"
elif [[ ${1:-} == --checklist-fast ]]; then
  shift
  python3 -m evaluation.objective16.run "$@"
elif [[ ${1:-} == --checklist ]]; then
  shift
  python3 -m evaluation.objective15.run "$@"
else
  python3 -m evaluation.objective14.run "$@"
fi
