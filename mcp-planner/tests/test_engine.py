from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from engine import (
    PlannerEngine,
    TaskUnavailableError,
    ValidationError,
)


def plan_with_tasks(*tasks: dict) -> list[dict]:
    return [{"title": "Implementation", "tasks": list(tasks)}]


def task(task_id: str, dependencies: list[str] | None = None) -> dict:
    return {
        "id": task_id,
        "title": f"Task {task_id}",
        "description": "",
        "dependencies": dependencies or [],
        "artifacts": [],
    }


def test_create_plan_validates_dag_and_reports_independent_ready_tasks(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    result = engine.create_plan(
        "Delivery",
        "Build and validate",
        [
            {"title": "Build", "tasks": [task("foundation"), task("docs"), task("release", ["foundation"])]},
            {"title": "Review", "tasks": [task("review", ["docs", "release"])]},
        ],
        plan_id="delivery",
    )

    ready = engine.get_ready_tasks()
    assert result["plan_id"] == "delivery"
    assert {item["id"] for item in ready["tasks"]} == {"foundation", "docs"}
    assert ready["can_parallelize"] is True


def test_cycle_is_rejected_without_persisting_partial_plan(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    with pytest.raises(ValidationError, match="cycle"):
        engine.create_plan(
            "Circular",
            "",
            plan_with_tasks(task("a", ["b"]), task("b", ["a"])),
            plan_id="circular",
        )

    assert engine.get_plan_status()["plans"] == []


def test_claim_is_atomic_and_dependencies_must_be_completed(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    engine.create_plan(
        "Sequence",
        "",
        plan_with_tasks(task("first"), task("second", ["first"])),
    )
    with pytest.raises(TaskUnavailableError, match="incomplete dependencies"):
        engine.claim_task("second", "agent-1")

    barrier = threading.Barrier(2)

    def claim(agent_id: str) -> str:
        barrier.wait()
        try:
            engine.claim_task("first", agent_id)
            return "claimed"
        except TaskUnavailableError:
            return "unavailable"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(claim, ["agent-a", "agent-b"]))
    assert sorted(outcomes) == ["claimed", "unavailable"]

    status = engine.get_plan_status()
    assert len(status["active_locks"]) == 1
    assert status["active_locks"][0]["agent_id"] in {"agent-a", "agent-b"}


def test_completion_persists_compacted_context_and_unlocks_dependents(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    engine.create_plan(
        "Release",
        "",
        plan_with_tasks(task("compile"), task("test", ["compile"]), task("announce")),
    )
    engine.claim_task("compile", "builder")
    completed = engine.complete_task(
        "compile",
        "Build passed; generated the release bundle.",
        ["dist/release.zip"],
    )

    assert [item["id"] for item in completed["newly_ready"]] == ["test"]
    assert completed["can_parallelize"] is True
    assert completed["parallel_groups"] == [["announce", "test"]]
    status = engine.get_plan_status()
    compile_task = next(
        item
        for item in status["plans"][0]["subplans"][0]["tasks"]
        if item["id"] == "compile"
    )
    assert compile_task["summary"] == "Build passed; generated the release bundle."
    assert compile_task["artifacts"] == ["dist/release.zip"]
    assert compile_task["locked_by"] is None


def test_blocking_records_reason_releases_lock_and_blocks_dependents(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    engine.create_plan("Blocked", "", plan_with_tasks(task("blocked"), task("child", ["blocked"])))
    engine.claim_task("blocked", "agent")
    blocked = engine.block_task("blocked", "Waiting for human approval.")

    assert blocked["status"] == "blocked"
    assert blocked["locked_by"] is None
    assert blocked["block_reason"] == "Waiting for human approval."
    assert engine.get_ready_tasks()["tasks"] == []


def test_parallel_readiness_and_claims_prevent_file_scope_collisions(
    tmp_path: Path,
) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    engine.create_plan(
        "File ownership",
        "",
        [
            {
                "title": "Edits",
                "tasks": [
                    {**task("left"), "artifacts": ["src/shared/module.py"]},
                    {**task("right"), "artifacts": ["src/shared"]},
                    {**task("independent"), "artifacts": ["docs/readme.md"]},
                ],
            }
        ],
    )

    ready = engine.get_ready_tasks()
    assert ready["can_parallelize"] is True
    assert ready["parallel_groups"] == [["independent", "left"], ["right"]]
    assert {item["id"] for item in ready["tasks"]} == {"left", "right", "independent"}

    engine.claim_task("left", "agent-1")
    assert {item["id"] for item in engine.get_ready_tasks()["tasks"]} == {"independent"}
    with pytest.raises(TaskUnavailableError, match="overlaps files reserved"):
        engine.claim_task("right", "agent-2")


def test_artifact_scope_rejects_paths_outside_project_root(tmp_path: Path) -> None:
    engine = PlannerEngine(tmp_path / "plan.db")
    with pytest.raises(ValidationError, match="relative to the project root"):
        engine.create_plan(
            "Unsafe scope",
            "",
            [
                {
                    "title": "Work",
                    "tasks": [{**task("outside"), "artifacts": ["../shared/file.py"]}],
                }
            ],
        )


def test_default_database_is_resolved_from_current_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_project = tmp_path / "one"
    second_project = tmp_path / "two"
    first_project.mkdir()
    second_project.mkdir()

    monkeypatch.chdir(first_project)
    PlannerEngine().create_plan("One", "", plan_with_tasks(task("one")))
    monkeypatch.chdir(second_project)
    PlannerEngine().create_plan("Two", "", plan_with_tasks(task("two")))

    assert (first_project / ".agent" / "plan.db").is_file()
    assert (second_project / ".agent" / "plan.db").is_file()
    assert os.path.realpath(first_project / ".agent" / "plan.db") != os.path.realpath(
        second_project / ".agent" / "plan.db"
    )
