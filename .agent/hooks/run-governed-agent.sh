#!/usr/bin/env bash
set -eu
hook_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [ -n "${GOVERNED_AGENT_PYTHON:-}" ]; then
  python_bin="$GOVERNED_AGENT_PYTHON"
elif command -v python3 >/dev/null 2>&1; then
  python_bin=python3
elif command -v python >/dev/null 2>&1; then
  python_bin=python
else
  echo 'GOVERNED AGENT: Python indisponivel; verificacao bloqueada' >&2
  exit 2
fi
if "$python_bin" "$hook_dir/governed_agent.py" "$@"; then
  exit 0
fi
# Claude hooks require exit 2 to block, even if a dependency failed.
exit 2
