# MCP Plan Orchestrator

SQLite-backed hierarchical planning and task locking for Kilo Code and OpenCode. The MCP server uses STDIO and creates the active project's `.agent/plan.db` on demand. A separate local FastAPI monitor reads the database in read-only mode.

## Install once per machine

From the canonical `ai-core-standards` checkout, install `uv` and run:

```bash
./install-global.sh
```

PowerShell:

```powershell
.\install-global.ps1
```

The installer runs `uv sync --project mcp-planner --no-dev`. Runtime dependencies live in `mcp-planner/.venv`; system Python is not modified. The committed `uv.lock` pins the resolved dependency graph. The MCP command uses `uv run --project ... --no-dev`, so it repairs a missing environment or synchronizes absent packages on server startup in the same isolated `.venv`. The script registers `plan-orchestrator` and the shared `GLOBAL_AGENTS.md` in both global client configurations. Existing settings are preserved, an existing config gets a `.bak` backup, and conflicting server entries are reported rather than overwritten.

Run the bootstrap once per machine and again after updating this checkout. If the virtual environment or packages are missing later, `uv run` restores them when Kilo or OpenCode starts the MCP server. In each target project, the MCP process runs in the client's project working directory; packages are not installed into each project. Only `.agent/plan.db` is project-local and is created on first MCP tool use.

## Verify client discovery

Restart Kilo Code and OpenCode after installation.

- Kilo CLI: `kilo mcp list`.
- Kilo VS Code: **Settings → Agent Behaviour → MCP Servers**; `plan-orchestrator` should be enabled.
- OpenCode CLI/Desktop: `opencode mcp list`.
- Start a project session and confirm that the six `plan_*` tools are available. The first `plan_*` call creates that project's `.agent/plan.db`.

Global configuration paths:

- Kilo: `~/.config/kilo/kilo.jsonc` or `kilo.json`.
- OpenCode: `~/.config/opencode/opencode.jsonc` or `opencode.json`.

The registration helper handles JSONC comments and trailing commas, preserves parsed settings, writes atomically, and creates a backup before replacing an existing configuration. Existing comments are retained in the backup; the updated config is serialized as standard JSON.

## Plan and execute

Create one hierarchical plan with stable, unique task IDs. Dependencies refer to task IDs anywhere in that same plan. `artifacts` is required at planning time: declare expected relative file paths, or use an empty array only when that task will not write files. The engine rejects overlapping work while an agent holds a lock:

```json
{
  "title": "Ship reporting",
  "description": "Build and verify the reporting change.",
  "plan_id": "reporting-release",
  "subplans": [
    {
      "title": "Implementation",
      "tasks": [
        {"id": "report-api", "title": "Add report API", "description": "Implement the read endpoint.", "dependencies": [], "artifacts": ["src/reports/api.py"]},
        {"id": "report-ui", "title": "Add report view", "description": "Render report data.", "dependencies": [], "artifacts": ["src/reports/view.py"]},
        {"id": "report-tests", "title": "Validate report flow", "description": "Test API and UI behavior.", "dependencies": ["report-api", "report-ui"], "artifacts": ["tests/test_reports.py"]}
      ]
    }
  ]
}
```

Use the tools in this order:

1. `plan_create` with `title`, `description`, and `subplans`; provide task `id`, `title`, and optional `description`/`dependencies`.
2. `plan_get_next_tasks`; parallelize only task IDs grouped together in `parallel_groups`. `can_parallelize` is true when at least one group contains multiple tasks. Each agent must claim a distinct task. The engine compares declared file/directory paths (including parent-directory overlaps) and excludes work conflicting with active claims. Declare all expected relative write paths; the agent must still check non-file side effects and undeclared edits.
3. `plan_claim_task(task_id, agent_id)` before work. A SQLite `BEGIN IMMEDIATE` transaction grants a task to one agent; competing claims fail explicitly.
4. Implement and validate the claimed microtask. Then call `plan_complete_task(task_id, summary, artifacts)` with a compact result and the actual file paths. Its result includes both newly unblocked work and the full ready set with collision-free groups.
5. If human input or an external prerequisite blocks progress, call `plan_block_task(task_id, reason)`. A blocked task releases its lock and is excluded from readiness.
6. Use `plan_status` to inspect the full hierarchy, task history, locks and progress.

Dependencies must reference tasks in the new plan. Self-dependencies, unknown IDs and cycles are rejected before any rows are committed. A task becomes ready only when every dependency is completed, its plan is active and its declared file scope does not overlap an active claim. `artifacts` supplied at creation describes the planned write scope; `plan_complete_task` replaces it with the actual touched paths.

## Monitor

Run from the target project's root after the planner database has been initialized:

```bash
/absolute/path/to/ai-core-standards/mcp-planner/.venv/bin/python \
  /absolute/path/to/ai-core-standards/mcp-planner/monitor.py \
  --db .agent/plan.db --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/`. The page refreshes every two seconds and shows plan/subplan progress, task states, agent locks, block reasons, compacted summaries and artifacts. `GET /api/status` exposes the same tree as JSON. If `--db` is omitted, the monitor reads `.agent/plan.db` under its current working directory. A missing database returns HTTP 404 and is not created by the monitor.

The monitor binds to loopback by default and has no authentication. Do not bind it to a public or shared network interface without adding an appropriate authenticated reverse proxy.

## Development and tests

From this directory:

```bash
uv sync --all-groups
uv run pytest
```

The tests cover DAG validation, cycles, independent ready tasks, concurrent claims, task completion/unblocking, locks, block reasons, project-local database selection, read-only monitor behavior, and safe JSONC client registration.
