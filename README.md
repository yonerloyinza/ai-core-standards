# ai-core-standards

Núcleo reutilizable de gobernanza de ingeniería, calidad y memoria de agentes para proyectos de software. Se integra como Git submodule para mantener las reglas compartidas versionadas y actualizables sin imponer lenguaje, framework o arquitectura.

## Estructura

- `core/`: flujo de trabajo, estándares universales de código y memoria persistente.
- `skills/`: procedimientos detallados para Git/Conventional Commits y validación basada en pruebas.
- `templates/`: estado JSON inicial e instrucciones de proyecto para `AGENTS.md`.
- `install.sh`, `install.ps1`: instaladores para Bash y PowerShell.
- `mcp-planner/`: servidor MCP con planificador SQLite, monitor local y pruebas.
- `GLOBAL_AGENTS.md`: reglas compartidas para clientes configurados globalmente.
- `install-global.sh`, `install-global.ps1`: bootstrap aislado y registro MCP global.

## Vincular a un proyecto nuevo

Requisitos: Git instalado y ejecutar el comando desde la raíz de un repositorio Git ya inicializado. En Linux o macOS, usa una sola línea:

```bash
git submodule add https://github.com/yonerloyinza/ai-core-standards .ai-core && bash .ai-core/install.sh
```

En PowerShell:

```powershell
git submodule add https://github.com/yonerloyinza/ai-core-standards .ai-core; if ($LASTEXITCODE -eq 0) { & .\.ai-core\install.ps1 }
```

El instalador añade o inicializa `.ai-core`, crea `.agent/` y `docs/`, copia `.agent/STATE.json` y `AGENTS.md` solo si no existen y conserva cualquier archivo previo. Completa ambos archivos con los datos del proyecto. No crea commits ni hace push.

Para personalizar la URL en Bash, define `AI_CORE_STANDARDS_URL` antes de ejecutar el instalador. En PowerShell, proporciona `-RepositoryUrl <URL>`.

Los proyectos que usen Cursor o Claude Code pueden crear `.cursorrules` o `CLAUDE.md` con instrucciones para leer `AGENTS.md` y `.ai-core/core/`. El instalador lo informa sin crear archivos de configuración de herramienta que puedan entrar en conflicto con reglas existentes.

## Instalar el planificador MCP

Instala `uv` y ejecuta una vez por máquina desde este checkout para preparar `mcp-planner/.venv`, instalar solo las dependencias de ejecución desde el lockfile y registrar `plan-orchestrator` en la configuración global de Kilo Code y OpenCode:

```bash
./install-global.sh
```

En Windows PowerShell:

```powershell
.\install-global.ps1
```

Los instaladores crean respaldos antes de cambiar configuraciones existentes y conservan sus ajustes. El comando usa `uv run`, que prepara o sincroniza las dependencias ausentes en `mcp-planner/.venv` al iniciar el servidor, sin modificar Python del sistema ni crear un entorno en cada proyecto. Reinicia los clientes y verifica con `kilo mcp list` y `opencode mcp list`; en la extensión Kilo revisa **Settings → Agent Behaviour → MCP Servers**. La herramienta MCP obtiene `.agent/plan.db` del directorio de trabajo del proyecto activo y lo crea con el primer uso.

El servidor MCP es local y usa STDIO. El monitor web es independiente; consulta [mcp-planner/README.md](./mcp-planner/README.md) para el flujo `plan_*`, pruebas y monitor. Al incluir el submódulo en un proyecto, no se instala Python en el sistema ni se crea un entorno por proyecto: los paquetes se preparan en el checkout global mediante este instalador y cada proyecto crea `.agent/plan.db` al primer uso de `plan_*`.

## Actualizar reglas en un proyecto existente

Desde la raíz del proyecto:

```bash
git submodule update --remote
```

Revisa los cambios de `.ai-core`, ejecuta las validaciones del proyecto y registra el nuevo puntero del submódulo en el repositorio anfitrión cuando corresponda. Cada proyecto fija su propia versión del núcleo; la actualización remota no cambia ese puntero hasta que se incluya en un commit del proyecto.

## Uso y mantenimiento

1. Lee `core/` al iniciar el trabajo y consulta las habilidades relevantes en `skills/`.
2. Mantén `.agent/STATE.json` para continuidad de tarea y `docs/` para decisiones y conocimiento duradero del proyecto.
3. Modifica las reglas globales aquí, verifica los documentos y scripts, y publica los cambios en el repositorio central mediante el flujo de revisión establecido para este repositorio.
