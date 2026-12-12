#!/usr/bin/env bash
set -euo pipefail

readonly SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly PLANNER_DIR="$SCRIPT_DIR/mcp-planner"

command -v uv >/dev/null 2>&1 || {
  printf 'Error: uv is required. Install it from https://docs.astral.sh/uv/ and rerun this script.\n' >&2
  exit 1
}

[[ -f "$PLANNER_DIR/pyproject.toml" ]] || {
  printf 'Error: planner project not found at %s\n' "$PLANNER_DIR" >&2
  exit 1
}

uv sync --project "$PLANNER_DIR" --no-dev
"$PLANNER_DIR/.venv/bin/python" "$PLANNER_DIR/register_global.py" --home "${HOME:?HOME must be set}"

cat <<'EOF'
Plan Orchestrator is installed for Kilo Code and OpenCode.
Restart each client and verify its MCP server list before using plan_* tools.
Each server process uses its active project working directory for .agent/plan.db.
EOF
