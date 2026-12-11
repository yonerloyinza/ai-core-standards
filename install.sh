#!/usr/bin/env bash
set -euo pipefail

readonly DEFAULT_REPOSITORY_URL="https://github.com/yonerloyinza/ai-core-standards"
readonly REPOSITORY_URL="${AI_CORE_STANDARDS_URL:-$DEFAULT_REPOSITORY_URL}"
readonly SUBMODULE_PATH=".ai-core"

fail() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

command -v git >/dev/null 2>&1 || fail "Git no está instalado o no está disponible en PATH."

repo_root="$(git rev-parse --show-toplevel 2>/dev/null)" \
  || fail "Ejecuta este instalador desde un repositorio Git."
cd "$repo_root"

submodule_path_key=""
if [[ -f .gitmodules ]]; then
  submodule_path_key="$(
    git config -f .gitmodules --get-regexp '^submodule\..*\.path$' 2>/dev/null \
      | awk '$2 == ".ai-core" { print $1; exit }' || true
  )"
fi

if [[ -e "$SUBMODULE_PATH" || -L "$SUBMODULE_PATH" || -n "$submodule_path_key" ]]; then
  [[ -n "$submodule_path_key" ]] \
    || fail "$SUBMODULE_PATH ya existe y no está registrado como el submódulo esperado; no se modificó."

  submodule_name="${submodule_path_key#submodule.}"
  submodule_name="${submodule_name%.path}"
  configured_url="$(git config -f .gitmodules --get "submodule.${submodule_name}.url" || true)"
  [[ "$configured_url" == "$REPOSITORY_URL" ]] \
    || fail "$SUBMODULE_PATH ya está configurado con otra URL ('$configured_url'); no se modificó."
  git submodule update --init -- "$SUBMODULE_PATH"
else
  git submodule add -- "$REPOSITORY_URL" "$SUBMODULE_PATH"
fi

[[ -f "$SUBMODULE_PATH/templates/STATE.template.json" ]] \
  || fail "No se encontró la plantilla de estado dentro de $SUBMODULE_PATH."
[[ -f "$SUBMODULE_PATH/templates/AGENTS.template.md" ]] \
  || fail "No se encontró la plantilla de instrucciones dentro de $SUBMODULE_PATH."

mkdir -p .agent docs

if [[ -e .agent/STATE.json ]]; then
  printf 'Se conserva .agent/STATE.json existente.\n'
else
  cp "$SUBMODULE_PATH/templates/STATE.template.json" .agent/STATE.json
  printf 'Creado .agent/STATE.json.\n'
fi

if [[ -e AGENTS.md ]]; then
  printf 'Se conserva AGENTS.md existente.\n'
else
  cp "$SUBMODULE_PATH/templates/AGENTS.template.md" AGENTS.md
  printf 'Creado AGENTS.md.\n'
fi

cat <<'EOF'
Instalación completada.
Revisa y completa AGENTS.md y .agent/STATE.json.
Para Cursor, crea .cursorrules con instrucciones que incluyan AGENTS.md y .ai-core/core/.
Para Claude Code, crea CLAUDE.md con instrucciones que incluyan AGENTS.md y .ai-core/core/.
EOF
