PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'completed', 'paused')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subplans (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    order_index INTEGER NOT NULL CHECK (order_index >= 0),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'in_progress', 'completed', 'blocked')),
    UNIQUE (plan_id, order_index)
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    subplan_id TEXT NOT NULL REFERENCES subplans(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'in_progress', 'completed', 'blocked')),
    dependencies TEXT NOT NULL DEFAULT '[]',
    locked_by TEXT,
    summary TEXT NOT NULL DEFAULT '',
    artifacts TEXT NOT NULL DEFAULT '[]',
    block_reason TEXT,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_subplans_plan_order
    ON subplans (plan_id, order_index);
CREATE INDEX IF NOT EXISTS idx_tasks_subplan
    ON tasks (subplan_id);
CREATE INDEX IF NOT EXISTS idx_tasks_status_lock
    ON tasks (status, locked_by);
