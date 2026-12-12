from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import httpx
import pytest

from engine import PlannerEngine
import monitor
from monitor import create_app


def test_monitor_serves_live_tree_locks_and_compacted_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / ".agent" / "plan.db"
    engine = PlannerEngine(database)
    engine.create_plan(
        "Monitor test",
        "Read-only tree",
        [
            {
                "title": "Work",
                "tasks": [
                    {
                        "id": "done",
                        "title": "Finished",
                        "description": "",
                        "dependencies": [],
                        "artifacts": ["src/app.py"],
                    },
                    {
                        "id": "active",
                        "title": "In progress",
                        "description": "",
                        "dependencies": [],
                        "artifacts": ["src/active.py"],
                    },
                ],
            }
        ],
    )
    engine.claim_task("active", "subagent-7")
    engine.claim_task("done", "agent-1")
    engine.complete_task("done", "Implemented and validated.", ["src/app.py"])
    before = engine.get_plan_status()

    connect_calls = []
    original_connect = sqlite3.connect

    def tracked_connect(database_name, *args, **kwargs):
        connect_calls.append((database_name, kwargs.get("uri", False)))
        return original_connect(database_name, *args, **kwargs)

    monkeypatch.setattr(monitor.sqlite3, "connect", tracked_connect)
    app = create_app(database)

    async def request_monitor():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get("/"), await client.get("/api/status")

    page, response = asyncio.run(request_monitor())

    assert page.status_code == 200
    assert "setInterval(refresh, 2000)" in page.text
    assert response.status_code == 200
    data = response.json()
    assert data["progress_percent"] == 50
    assert data["active_locks"][0]["agent_id"] == "subagent-7"
    tasks = data["plans"][0]["subplans"][0]["tasks"]
    completed = next(item for item in tasks if item["id"] == "done")
    assert completed["summary"] == "Implemented and validated."
    assert completed["artifacts"] == ["src/app.py"]
    assert engine.get_plan_status() == before
    assert [call for call in connect_calls if call[1]] == [
        (f"{database.as_uri()}?mode=ro", True)
    ]


def test_monitor_reports_missing_database_without_creating_it(tmp_path: Path) -> None:
    database = tmp_path / ".agent" / "plan.db"

    async def request_status():
        transport = httpx.ASGITransport(app=create_app(database))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get("/api/status")

    response = asyncio.run(request_status())

    assert response.status_code == 404
    assert not database.exists()
