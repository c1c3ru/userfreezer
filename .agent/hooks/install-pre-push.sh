#!/usr/bin/env bash
# Install only in this clone. Never replace an existing hook or redirect other hooks.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
if git config --get core.hooksPath >/dev/null; then
  echo 'core.hooksPath configurado. Integre o pre-push manualmente.' >&2
  exit 2
fi
hooks="$(git rev-parse --git-path hooks)"
mkdir -p -- "$hooks"
hook="$hooks/pre-push"
if [[ -e "$hook" || -L "$hook" ]]; then
  echo 'Hook pre-push existente. Integre a verificacao manualmente.' >&2
  exit 2
fi
set -C
cat > "$hook" <<'HOOK'
#!/bin/sh
exec bash .agent/hooks/run-governed-agent.sh pre-push "$1"
HOOK
chmod +x "$hook"
echo "Instalado: $hook"
