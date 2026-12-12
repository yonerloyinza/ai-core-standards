from __future__ import annotations

import heapq
import json
import posixpath
import sqlite3
import uuid
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterator


class PlannerError(Exception):
    """Base exception for invalid planner operations."""


class ValidationError(PlannerError):
    """Raised when a plan or task input violates planner invariants."""


class NotFoundError(PlannerError):
    """Raised when a requested plan or task does not exist."""


class TaskUnavailableError(PlannerError):
    """Raised when a task is not eligible for the requested transition."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _non_empty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string.")
    return value.strip()


def _json_string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValidationError(f"{field} must be an array of strings.")
    if any(not item.strip() for item in value):
        raise ValidationError(f"{field} must not contain empty strings.")
    if len(set(value)) != len(value):
        raise ValidationError(f"{field} must not contain duplicate values.")
    return value


def _scope_parts(paths: Sequence[str]) -> list[tuple[str, ...]]:
    normalized = []
    for path in paths:
        value = posixpath.normpath(path.replace("\\", "/"))
        normalized.append(tuple(part.casefold() for part in PurePosixPath(value).parts))
    return normalized


def _artifact_paths(value: Any, field: str) -> list[str]:
    paths = _json_string_list(value, field)
    for path in paths:
        normalized = posixpath.normpath(path.replace("\\", "/"))
        if (
            PurePosixPath(normalized).is_absolute()
            or PureWindowsPath(path).drive
            or normalized == ".."
            or normalized.startswith("../")
        ):
            raise ValidationError(f"{field} paths must stay relative to the project root.")
    return paths


def _scopes_conflict(left: Sequence[str], right: Sequence[str]) -> bool:
    for left_parts in _scope_parts(left):
        for right_parts in _scope_parts(right):
            if (
                not left_parts
                or not right_parts
                or left_parts == right_parts
                or left_parts == right_parts[: len(left_parts)]
                or right_parts == left_parts[: len(right_parts)]
            ):
                return True
    return False


def _parallel_groups(tasks: Sequence[dict[str, Any]]) -> list[list[str]]:
    groups: list[list[dict[str, Any]]] = []
    for task in tasks:
        for group in groups:
            if all(not _scopes_conflict(task["artifacts"], peer["artifacts"]) for peer in group):
                group.append(task)
                break
        else:
            groups.append([task])
    return [[task["id"] for task in group] for group in groups]


def _task_from_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "subplan_id": row["subplan_id"],
        "title": row["title"],
        "description": row["description"],
        "status": row["status"],
        "dependencies": json.loads(row["dependencies"]),
        "locked_by": row["locked_by"],
        "summary": row["summary"],
        "artifacts": json.loads(row["artifacts"]),
        "block_reason": row["block_reason"],
        "updated_at": row["updated_at"],
    }


def _ready_tasks(connection: sqlite3.Connection) -> dict[str, Any]:
    rows = connection.execute(
        """
        SELECT t.*, sp.plan_id, p.title AS plan_title
        FROM tasks AS t
        JOIN subplans AS sp ON sp.id = t.subplan_id
        JOIN plans AS p ON p.id = sp.plan_id
        WHERE t.status = 'pending'
          AND t.locked_by IS NULL
          AND p.status = 'active'
        ORDER BY p.created_at, sp.order_index, t.updated_at, t.id
        """
    ).fetchall()
    statuses = {
        row["id"]: row["status"]
        for row in connection.execute("SELECT id, status FROM tasks")
    }
    locked_scopes = [
        json.loads(row["artifacts"])
        for row in connection.execute(
            "SELECT artifacts FROM tasks WHERE status = 'in_progress' AND locked_by IS NOT NULL"
        )
    ]
    ready = []
    for row in rows:
        task = _task_from_row(row)
        if (
            all(statuses.get(dependency) == "completed" for dependency in task["dependencies"])
            and not any(_scopes_conflict(task["artifacts"], scope) for scope in locked_scopes)
        ):
            task["plan_id"] = row["plan_id"]
            task["plan_title"] = row["plan_title"]
            ready.append(task)
    parallel_groups = _parallel_groups(ready)
    return {
        "tasks": ready,
        "parallel_groups": parallel_groups,
        "can_parallelize": any(len(group) > 1 for group in parallel_groups),
    }


def plan_status_from_connection(connection: sqlite3.Connection) -> dict[str, Any]:
    plan_rows = connection.execute(
        "SELECT id, title, description, status, created_at FROM plans ORDER BY created_at, id"
    ).fetchall()
    plans: list[dict[str, Any]] = []
    total_tasks = 0
    completed_tasks = 0
    active_locks = []

    for plan_row in plan_rows:
        subplan_rows = connection.execute(
            """
            SELECT id, plan_id, title, order_index, status
            FROM subplans WHERE plan_id = ? ORDER BY order_index, id
            """,
            (plan_row["id"],),
        ).fetchall()
        subplans = []
        plan_task_count = 0
        plan_completed_count = 0
        for subplan_row in subplan_rows:
            task_rows = connection.execute(
                "SELECT * FROM tasks WHERE subplan_id = ? ORDER BY updated_at, id",
                (subplan_row["id"],),
            ).fetchall()
            tasks = [_task_from_row(task_row) for task_row in task_rows]
            plan_task_count += len(tasks)
            plan_completed_count += sum(task["status"] == "completed" for task in tasks)
            for task in tasks:
                if task["locked_by"] is not None:
                    active_locks.append(
                        {
                            "task_id": task["id"],
                            "task_title": task["title"],
                            "agent_id": task["locked_by"],
                        }
                    )
            subplans.append(
                {
                    "id": subplan_row["id"],
                    "plan_id": subplan_row["plan_id"],
                    "title": subplan_row["title"],
                    "order_index": subplan_row["order_index"],
                    "status": subplan_row["status"],
                    "tasks": tasks,
                    "total_tasks": len(tasks),
                    "completed_tasks": sum(task["status"] == "completed" for task in tasks),
                    "progress_percent": (
                        round(100 * sum(task["status"] == "completed" for task in tasks) / len(tasks), 2)
                        if tasks
                        else 0.0
                    ),
                }
            )
        total_tasks += plan_task_count
        completed_tasks += plan_completed_count
        plans.append(
            {
                "id": plan_row["id"],
                "title": plan_row["title"],
                "description": plan_row["description"],
                "status": plan_row["status"],
                "created_at": plan_row["created_at"],
                "subplans": subplans,
                "total_tasks": plan_task_count,
                "completed_tasks": plan_completed_count,
                "progress_percent": (
                    round(100 * plan_completed_count / plan_task_count, 2)
                    if plan_task_count
                    else 0.0
                ),
            }
        )
    return {
        "plans": plans,
        "active_locks": active_locks,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "progress_percent": (
            round(100 * completed_tasks / total_tasks, 2) if total_tasks else 0.0
        ),
    }


class PlannerEngine:
    """SQLite planner; by default each operation resolves the current project's cwd."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._db_path = Path(db_path).expanduser().resolve() if db_path is not None else None
        self._schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

    def _resolve_db_path(self) -> Path:
        if self._db_path is not None:
            return self._db_path
        return Path.cwd() / ".agent" / "plan.db"

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        path = self._resolve_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=10, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            connection.executescript(self._schema)
            yield connection
        finally:
            connection.close()

    @staticmethod
    def _begin(connection: sqlite3.Connection) -> None:
        connection.execute("BEGIN IMMEDIATE")

    @staticmethod
    def _commit(connection: sqlite3.Connection) -> None:
        connection.commit()

    @staticmethod
    def _rollback(connection: sqlite3.Connection) -> None:
        if connection.in_transaction:
            connection.rollback()

    @staticmethod
    def _validate_acyclic(task_dependencies: Mapping[str, Sequence[str]]) -> None:
        dependents: dict[str, list[str]] = {task_id: [] for task_id in task_dependencies}
        remaining_dependencies = {
            task_id: len(dependencies)
            for task_id, dependencies in task_dependencies.items()
        }
        for task_id, dependencies in task_dependencies.items():
            for dependency in dependencies:
                dependents[dependency].append(task_id)
        ready = [task_id for task_id, count in remaining_dependencies.items() if count == 0]
        heapq.heapify(ready)
        visited_count = 0
        while ready:
            task_id = heapq.heappop(ready)
            visited_count += 1
            for dependent in dependents[task_id]:
                remaining_dependencies[dependent] -= 1
                if remaining_dependencies[dependent] == 0:
                    heapq.heappush(ready, dependent)
        if visited_count != len(task_dependencies):
            task_id = next(
                task_id for task_id, count in remaining_dependencies.items() if count > 0
            )
            raise ValidationError(f"Dependency cycle detected at task '{task_id}'.")

    def create_plan(
        self,
        title: str,
        description: str,
        subplans: Sequence[Mapping[str, Any]],
        plan_id: str | None = None,
    ) -> dict[str, Any]:
        normalized_title = _non_empty_string(title, "title")
        if not isinstance(description, str):
            raise ValidationError("description must be a string.")
        if not isinstance(subplans, Sequence) or isinstance(subplans, (str, bytes)) or not subplans:
            raise ValidationError("subplans must be a non-empty array.")
        normalized_plan_id = (
            uuid.uuid4().hex if plan_id is None else _non_empty_string(plan_id, "plan_id")
        )

        normalized_subplans = []
        task_dependencies: dict[str, list[str]] = {}
        for subplan_index, subplan in enumerate(subplans):
            if not isinstance(subplan, Mapping):
                raise ValidationError(f"subplans[{subplan_index}] must be an object.")
            subplan_title = _non_empty_string(subplan.get("title"), f"subplans[{subplan_index}].title")
            tasks = subplan.get("tasks")
            if not isinstance(tasks, list) or not tasks:
                raise ValidationError(f"subplans[{subplan_index}].tasks must be a non-empty array.")
            normalized_tasks = []
            for task_index, task in enumerate(tasks):
                location = f"subplans[{subplan_index}].tasks[{task_index}]"
                if not isinstance(task, Mapping):
                    raise ValidationError(f"{location} must be an object.")
                task_id = _non_empty_string(task.get("id"), f"{location}.id")
                task_title = _non_empty_string(task.get("title"), f"{location}.title")
                task_description = task.get("description", "")
                if not isinstance(task_description, str):
                    raise ValidationError(f"{location}.description must be a string.")
                dependencies = _json_string_list(task.get("dependencies", []), f"{location}.dependencies")
                if "artifacts" not in task:
                    raise ValidationError(
                        f"{location}.artifacts is required; use an empty array when the task writes no files."
                    )
                artifacts = _artifact_paths(task.get("artifacts", []), f"{location}.artifacts")
                if task_id in task_dependencies:
                    raise ValidationError(f"Duplicate task id '{task_id}'.")
                task_dependencies[task_id] = dependencies
                normalized_tasks.append(
                    {
                        "id": task_id,
                        "title": task_title,
                        "description": task_description,
                        "dependencies": dependencies,
                        "artifacts": artifacts,
                    }
                )
            normalized_subplans.append(
                {
                    "id": uuid.uuid4().hex,
                    "title": subplan_title,
                    "order_index": subplan_index,
                    "tasks": normalized_tasks,
                }
            )

        for task_id, dependencies in task_dependencies.items():
            unknown = sorted(set(dependencies) - task_dependencies.keys())
            if unknown:
                raise ValidationError(
                    f"Task '{task_id}' has dependencies outside this plan: {', '.join(unknown)}."
                )
            if task_id in dependencies:
                raise ValidationError(f"Task '{task_id}' cannot depend on itself.")
        self._validate_acyclic(task_dependencies)

        with self._connection() as connection:
            self._begin(connection)
            try:
                connection.execute(
                    "INSERT INTO plans (id, title, description, status, created_at) VALUES (?, ?, ?, 'active', ?)",
                    (normalized_plan_id, normalized_title, description, _now()),
                )
                for subplan in normalized_subplans:
                    connection.execute(
                        """
                        INSERT INTO subplans (id, plan_id, title, order_index, status)
                        VALUES (?, ?, ?, ?, 'pending')
                        """,
                        (subplan["id"], normalized_plan_id, subplan["title"], subplan["order_index"]),
                    )
                    for task in subplan["tasks"]:
                        connection.execute(
                            """
                            INSERT INTO tasks
                                (id, subplan_id, title, description, status, dependencies,
                                 locked_by, summary, artifacts, block_reason, updated_at)
                            VALUES (?, ?, ?, ?, 'pending', ?, NULL, '', ?, NULL, ?)
                            """,
                            (
                                task["id"],
                                subplan["id"],
                                task["title"],
                                task["description"],
                                json.dumps(task["dependencies"]),
                                json.dumps(task["artifacts"]),
                                _now(),
                            ),
                        )
                self._commit(connection)
            except sqlite3.IntegrityError as exc:
                self._rollback(connection)
                raise ValidationError(f"Could not create plan: {exc}") from exc
            except Exception:
                self._rollback(connection)
                raise
        return {
            "plan_id": normalized_plan_id,
            "subplan_ids": [subplan["id"] for subplan in normalized_subplans],
            "task_ids": list(task_dependencies),
        }

    def get_ready_tasks(self) -> dict[str, Any]:
        with self._connection() as connection:
            return _ready_tasks(connection)

    def claim_task(self, task_id: str, agent_id: str) -> dict[str, Any]:
        normalized_task_id = _non_empty_string(task_id, "task_id")
        normalized_agent_id = _non_empty_string(agent_id, "agent_id")
        with self._connection() as connection:
            self._begin(connection)
            try:
                row = connection.execute(
                    """
                    SELECT t.*, sp.plan_id, p.status AS plan_status
                    FROM tasks AS t
                    JOIN subplans AS sp ON sp.id = t.subplan_id
                    JOIN plans AS p ON p.id = sp.plan_id
                    WHERE t.id = ?
                    """,
                    (normalized_task_id,),
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"Task '{normalized_task_id}' does not exist.")
                if row["status"] != "pending" or row["locked_by"] is not None:
                    raise TaskUnavailableError(
                        f"Task '{normalized_task_id}' is {row['status']} and cannot be claimed."
                    )
                if row["plan_status"] != "active":
                    raise TaskUnavailableError(
                        f"Task '{normalized_task_id}' belongs to a {row['plan_status']} plan."
                    )
                dependencies = json.loads(row["dependencies"])
                completed = {
                    dep_row["id"]
                    for dep_row in connection.execute(
                        f"SELECT id FROM tasks WHERE id IN ({','.join('?' for _ in dependencies)}) "
                        "AND status = 'completed'",
                        dependencies,
                    )
                } if dependencies else set()
                if completed != set(dependencies):
                    raise TaskUnavailableError(
                        f"Task '{normalized_task_id}' has incomplete dependencies."
                    )
                requested_scope = json.loads(row["artifacts"])
                for locked_row in connection.execute(
                    """
                    SELECT id, artifacts FROM tasks
                    WHERE status = 'in_progress' AND locked_by IS NOT NULL AND id != ?
                    """,
                    (normalized_task_id,),
                ):
                    if _scopes_conflict(requested_scope, json.loads(locked_row["artifacts"])):
                        raise TaskUnavailableError(
                            f"Task '{normalized_task_id}' overlaps files reserved by "
                            f"task '{locked_row['id']}'."
                        )
                updated_at = _now()
                result = connection.execute(
                    """
                    UPDATE tasks SET status = 'in_progress', locked_by = ?, updated_at = ?
                    WHERE id = ? AND status = 'pending' AND locked_by IS NULL
                    """,
                    (normalized_agent_id, updated_at, normalized_task_id),
                )
                if result.rowcount != 1:
                    raise TaskUnavailableError(f"Task '{normalized_task_id}' was claimed concurrently.")
                self._refresh_rollups(connection, row["plan_id"])
                self._commit(connection)
                updated = connection.execute("SELECT * FROM tasks WHERE id = ?", (normalized_task_id,)).fetchone()
                return _task_from_row(updated)
            except Exception:
                self._rollback(connection)
                raise

    def complete_task(
        self,
        task_id: str,
        summary: str,
        artifacts: Sequence[str],
    ) -> dict[str, Any]:
        normalized_task_id = _non_empty_string(task_id, "task_id")
        if not isinstance(summary, str) or not summary.strip():
            raise ValidationError("summary must be a non-empty string.")
        if not isinstance(artifacts, Sequence) or isinstance(artifacts, (str, bytes)):
            raise ValidationError("artifacts must be an array of strings.")
        normalized_artifacts = _artifact_paths(list(artifacts), "artifacts")
        with self._connection() as connection:
            self._begin(connection)
            try:
                before = {task["id"] for task in _ready_tasks(connection)["tasks"]}
                row = connection.execute(
                    """
                    SELECT t.*, sp.plan_id
                    FROM tasks AS t JOIN subplans AS sp ON sp.id = t.subplan_id
                    WHERE t.id = ?
                    """,
                    (normalized_task_id,),
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"Task '{normalized_task_id}' does not exist.")
                if row["status"] != "in_progress" or row["locked_by"] is None:
                    raise TaskUnavailableError(
                        f"Task '{normalized_task_id}' must be claimed before it can be completed."
                    )
                connection.execute(
                    """
                    UPDATE tasks
                    SET status = 'completed', locked_by = NULL, summary = ?, artifacts = ?,
                        block_reason = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (summary.strip(), json.dumps(normalized_artifacts), _now(), normalized_task_id),
                )
                self._refresh_rollups(connection, row["plan_id"])
                ready_state = _ready_tasks(connection)
                newly_ready = [
                    task
                    for task in ready_state["tasks"]
                    if task["id"] not in before
                ]
                self._commit(connection)
                return {
                    "completed_task_id": normalized_task_id,
                    "newly_ready": newly_ready,
                    "ready_tasks": ready_state["tasks"],
                    "parallel_groups": ready_state["parallel_groups"],
                    "can_parallelize": ready_state["can_parallelize"],
                }
            except Exception:
                self._rollback(connection)
                raise

    def block_task(self, task_id: str, reason: str) -> dict[str, Any]:
        normalized_task_id = _non_empty_string(task_id, "task_id")
        normalized_reason = _non_empty_string(reason, "reason")
        with self._connection() as connection:
            self._begin(connection)
            try:
                row = connection.execute(
                    """
                    SELECT t.*, sp.plan_id FROM tasks AS t
                    JOIN subplans AS sp ON sp.id = t.subplan_id WHERE t.id = ?
                    """,
                    (normalized_task_id,),
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"Task '{normalized_task_id}' does not exist.")
                if row["status"] not in ("pending", "in_progress"):
                    raise TaskUnavailableError(
                        f"Task '{normalized_task_id}' is {row['status']} and cannot be blocked."
                    )
                connection.execute(
                    """
                    UPDATE tasks
                    SET status = 'blocked', locked_by = NULL, block_reason = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (normalized_reason, _now(), normalized_task_id),
                )
                self._refresh_rollups(connection, row["plan_id"])
                self._commit(connection)
                return _task_from_row(
                    connection.execute("SELECT * FROM tasks WHERE id = ?", (normalized_task_id,)).fetchone()
                )
            except Exception:
                self._rollback(connection)
                raise

    def get_plan_status(self) -> dict[str, Any]:
        with self._connection() as connection:
            return plan_status_from_connection(connection)

    @staticmethod
    def _refresh_rollups(connection: sqlite3.Connection, plan_id: str) -> None:
        subplans = connection.execute(
            "SELECT id FROM subplans WHERE plan_id = ?", (plan_id,)
        ).fetchall()
        for subplan in subplans:
            statuses = [
                row["status"]
                for row in connection.execute(
                    "SELECT status FROM tasks WHERE subplan_id = ?", (subplan["id"],)
                )
            ]
            if statuses and all(status == "completed" for status in statuses):
                status = "completed"
            elif any(task_status == "blocked" for task_status in statuses):
                status = "blocked"
            elif any(task_status == "in_progress" for task_status in statuses):
                status = "in_progress"
            else:
                status = "pending"
            connection.execute(
                "UPDATE subplans SET status = ? WHERE id = ?", (status, subplan["id"])
            )
        task_statuses = [
            row["status"]
            for row in connection.execute(
                """
                SELECT t.status FROM tasks AS t
                JOIN subplans AS sp ON sp.id = t.subplan_id
                WHERE sp.plan_id = ?
                """,
                (plan_id,),
            )
        ]
        if task_statuses and all(status == "completed" for status in task_statuses):
            connection.execute(
                "UPDATE plans SET status = 'completed' WHERE id = ?", (plan_id,)
            )
