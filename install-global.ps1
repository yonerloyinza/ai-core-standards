[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$scriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$plannerDirectory = Join-Path $scriptDirectory "mcp-planner"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is required. Install it from https://docs.astral.sh/uv/ and rerun this script."
}
if (-not (Test-Path -LiteralPath (Join-Path $plannerDirectory "pyproject.toml") -PathType Leaf)) {
    throw "Planner project not found at $plannerDirectory."
}

& uv sync --project $plannerDirectory --no-dev
if ($LASTEXITCODE -ne 0) {
    throw "uv failed to create or synchronize the isolated planner environment."
}

$python = Join-Path $plannerDirectory ".venv/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Planner virtual-environment interpreter is missing: $python"
}
& $python (Join-Path $plannerDirectory "register_global.py") --home $HOME
if ($LASTEXITCODE -ne 0) {
    throw "Failed to register the planner MCP server in client configuration."
}

Write-Host "Plan Orchestrator is installed for Kilo Code and OpenCode."
Write-Host "Restart each client and verify its MCP server list before using plan_* tools."
Write-Host "Each server process uses its active project working directory for .agent/plan.db."
