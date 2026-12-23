#!/usr/bin/env bash
set -eu
hook_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$hook_dir/run-governed-agent.sh" pre-edit "$@"
