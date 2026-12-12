from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from engine import plan_status_from_connection


INDEX_HTML = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Plan Orchestrator</title>
  <style>
    :root { color-scheme: light dark; font: 15px/1.5 system-ui, sans-serif; }
    body { max-width: 1100px; margin: 0 auto; padding: 1.5rem; }
    header { display: flex; flex-wrap: wrap; align-items: center; gap: 1rem; }
    h1 { margin: 0; font-size: 1.6rem; }
    .muted, .meta { opacity: .72; }
    .summary, .plan, .subplan { border: 1px solid #8886; border-radius: .65rem; padding: 1rem; margin: 1rem 0; }
    .subplan { margin-left: 1rem; }
    .task { border-left: 4px solid #888; padding: .65rem .8rem; margin: .6rem 0; background: #8881; }
    .task.in_progress { border-color: #e6a700; }
    .task.completed { border-color: #208a49; }
    .task.blocked { border-color: #d33; }
    .task.pending { border-color: #5684d8; }
    .row { display: flex; justify-content: space-between; gap: .75rem; align-items: baseline; }
    progress { width: 100%; height: .7rem; }
    .lock { color: #b87900; font-weight: 600; }
    .error { color: #d33; padding: 1rem 0; }
    details { margin-top: .4rem; }
    code { overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <header><h1>Plan Orchestrator</h1><span id="refreshed" class="muted">Conectando…</span></header>
  <div id="summary" class="summary"></div>
  <main id="plans"></main>
  <script>
    const summaryNode = document.querySelector("#summary");
    const plansNode = document.querySelector("#plans");
    const refreshedNode = document.querySelector("#refreshed");

    function element(tag, text, className) {
      const node = document.createElement(tag);
      if (text !== undefined) node.textContent = text;
      if (className) node.className = className;
      return node;
    }

    function renderTask(task) {
      const card = element("article", undefined, `task ${task.status}`);
      const row = element("div", undefined, "row");
      row.append(element("strong", task.title), element("span", task.status));
      card.append(row);
      if (task.description) card.append(element("p", task.description));
      if (task.locked_by) card.append(element("p", `Bloqueada por agente: ${task.locked_by}`, "lock"));
      if (task.block_reason) card.append(element("p", `Bloqueo: ${task.block_reason}`, "error"));
      if (task.dependencies.length) {
        card.append(element("p", `Dependencias: ${task.dependencies.join(", ")}`, "meta"));
      }
      if (task.summary || task.artifacts.length) {
        const details = document.createElement("details");
        details.append(element("summary", "Resumen compactado y archivos previstos/realizados"));
        if (task.summary) details.append(element("p", task.summary));
        if (task.artifacts.length) details.append(element("p", `Archivos: ${task.artifacts.join(", ")}`));
        card.append(details);
      }
      return card;
    }

    function render(data) {
      summaryNode.replaceChildren();
      const totals = element(
        "p",
        `${data.completed_tasks}/${data.total_tasks} tareas completadas · ${data.progress_percent}% de progreso · ${data.active_locks.length} locks activos`
      );
      const progress = document.createElement("progress");
      progress.max = 100;
      progress.value = data.progress_percent;
      summaryNode.append(totals, progress);

      plansNode.replaceChildren();
      if (!data.plans.length) plansNode.append(element("p", "Todavía no hay planes.", "muted"));
      for (const plan of data.plans) {
        const planNode = element("section", undefined, "plan");
        const title = element("div", undefined, "row");
        title.append(element("h2", plan.title), element("span", `${plan.status} · ${plan.progress_percent}%`));
        planNode.append(title);
        if (plan.description) planNode.append(element("p", plan.description));
        for (const subplan of plan.subplans) {
          const subplanNode = element("section", undefined, "subplan");
          const heading = element("div", undefined, "row");
          heading.append(element("h3", subplan.title), element("span", `${subplan.status} · ${subplan.progress_percent}%`));
          subplanNode.append(heading);
          for (const task of subplan.tasks) subplanNode.append(renderTask(task));
          planNode.append(subplanNode);
        }
        plansNode.append(planNode);
      }
    }

    async function refresh() {
      try {
        const response = await fetch("/api/status", { cache: "no-store" });
        if (!response.ok) {
          const body = await response.json();
          throw new Error(body.detail || `HTTP ${response.status}`);
        }
        render(await response.json());
        refreshedNode.textContent = `Actualizado: ${new Date().toLocaleTimeString()}`;
        refreshedNode.className = "muted";
      } catch (error) {
        refreshedNode.textContent = "No se pudo actualizar";
        refreshedNode.className = "error";
        summaryNode.replaceChildren(element("p", error.message, "error"));
      }
    }
    refresh();
    window.setInterval(refresh, 2000);
  </script>
</body>
</html>
"""


def _database_path(configured_path: str | Path | None) -> Path:
    return (
        Path(configured_path).expanduser().resolve()
        if configured_path is not None
        else Path.cwd() / ".agent" / "plan.db"
    )


def _read_status(database_path: Path) -> dict[str, Any]:
    if not database_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Planner database does not exist: {database_path}",
        )
    with sqlite3.connect(f"{database_path.as_uri()}?mode=ro", uri=True, timeout=5) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        try:
            return plan_status_from_connection(connection)
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Planner database could not be read: {exc}",
            ) from exc


def create_app(db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="Plan Orchestrator Monitor", docs_url=None, redoc_url=None)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return INDEX_HTML

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        return _read_status(_database_path(db_path))

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the read-only plan monitor.")
    parser.add_argument("--db", type=Path, help="SQLite database path; defaults to .agent/plan.db in cwd.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8765, help="TCP port (default: 8765).")
    args = parser.parse_args()
    uvicorn.run(create_app(args.db), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
