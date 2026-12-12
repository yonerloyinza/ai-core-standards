from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from engine import PlannerEngine


class TaskInput(BaseModel):
    id: str
    title: str
    description: str = ""
    dependencies: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(
        description="Expected file paths touched by the task; used to prevent concurrent write collisions.",
    )


class SubplanInput(BaseModel):
    title: str
    tasks: list[TaskInput]


mcp = FastMCP("plan-orchestrator")


@mcp.tool()
def plan_create(
    title: str,
    subplans: list[SubplanInput],
    description: str = "",
    plan_id: str | None = None,
) -> dict[str, Any]:
    """Create an active hierarchical plan after validating all task dependencies as a DAG."""
    return PlannerEngine().create_plan(
        title,
        description,
        [subplan.model_dump() for subplan in subplans],
        plan_id,
    )


@mcp.tool()
def plan_get_next_tasks() -> dict[str, Any]:
    """Return all currently ready, unlocked tasks and whether they can run in parallel."""
    return PlannerEngine().get_ready_tasks()


@mcp.tool()
def plan_claim_task(task_id: str, agent_id: str) -> dict[str, Any]:
    """Atomically claim a ready task for one agent or subagent."""
    return PlannerEngine().claim_task(task_id, agent_id)


@mcp.tool()
def plan_complete_task(
    task_id: str,
    summary: str,
    artifacts: list[str],
) -> dict[str, Any]:
    """Complete a claimed task, persist its compacted summary, and report newly ready tasks."""
    return PlannerEngine().complete_task(task_id, summary, artifacts)


@mcp.tool()
def plan_block_task(task_id: str, reason: str) -> dict[str, Any]:
    """Block a pending or claimed task, release its lock, and record the reason."""
    return PlannerEngine().block_task(task_id, reason)


@mcp.tool()
def plan_status() -> dict[str, Any]:
    """Return the complete plan tree, task summaries, locks, and completion progress."""
    return PlannerEngine().get_plan_status()


if __name__ == "__main__":
    mcp.run(transport="stdio")
