[CmdletBinding()]
param(
    [string]$RepositoryUrl = "https://github.com/yonerloyinza/ai-core-standards"
)

$ErrorActionPreference = "Stop"

function Stop-Install {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Error $Message
    exit 1
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Stop-Install "Git no está instalado o no está disponible en PATH."
}

$repoRootOutput = & git rev-parse --show-toplevel 2>$null
if ($LASTEXITCODE -ne 0 -or -not $repoRootOutput) {
    Stop-Install "Ejecuta este instalador desde un repositorio Git."
}
$repoRoot = ($repoRootOutput | Select-Object -First 1).Trim()
Set-Location -LiteralPath $repoRoot

$submodulePath = ".ai-core"
$submodulePathKey = $null
if (Test-Path -LiteralPath ".gitmodules" -PathType Leaf) {
    $submoduleEntries = & git config -f .gitmodules --list
    if ($LASTEXITCODE -ne 0) {
        Stop-Install "No se pudo leer .gitmodules."
    }
    foreach ($entry in $submoduleEntries) {
        $parts = $entry -split '=', 2
        if ($parts.Count -eq 2 -and $parts[0] -match '^submodule\..+\.path$' -and $parts[1] -eq $submodulePath) {
            $submodulePathKey = $parts[0]
            break
        }
    }
}

$submoduleExists = (Test-Path -LiteralPath $submodulePath) -or ($null -ne $submodulePathKey)
if ($submoduleExists) {
    if ($null -eq $submodulePathKey) {
        Stop-Install "$submodulePath ya existe y no está registrado como el submódulo esperado; no se modificó."
    }

    $submoduleName = $submodulePathKey -replace '^submodule\.', '' -replace '\.path$', ''
    $configuredUrl = & git config -f .gitmodules --get "submodule.$submoduleName.url"
    if ($LASTEXITCODE -ne 0 -or $configuredUrl -ne $RepositoryUrl) {
        Stop-Install "$submodulePath ya está configurado con otra URL ('$configuredUrl'); no se modificó."
    }
    & git submodule update --init -- $submodulePath
    if ($LASTEXITCODE -ne 0) {
        Stop-Install "No se pudo inicializar el submódulo $submodulePath."
    }
}
else {
    & git submodule add -- $RepositoryUrl $submodulePath
    if ($LASTEXITCODE -ne 0) {
        Stop-Install "No se pudo añadir $RepositoryUrl como submódulo."
    }
}

$stateTemplate = Join-Path $repoRoot "$submodulePath/templates/STATE.template.json"
$agentsTemplate = Join-Path $repoRoot "$submodulePath/templates/AGENTS.template.md"
if (-not (Test-Path -LiteralPath $stateTemplate -PathType Leaf)) {
    Stop-Install "No se encontró la plantilla de estado dentro de $submodulePath."
}
if (-not (Test-Path -LiteralPath $agentsTemplate -PathType Leaf)) {
    Stop-Install "No se encontró la plantilla de instrucciones dentro de $submodulePath."
}

New-Item -ItemType Directory -Force -Path ".agent", "docs" | Out-Null

$statePath = Join-Path $repoRoot ".agent/STATE.json"
if (Test-Path -LiteralPath $statePath) {
    Write-Host "Se conserva .agent/STATE.json existente."
}
else {
    Copy-Item -LiteralPath $stateTemplate -Destination $statePath
    Write-Host "Creado .agent/STATE.json."
}

$agentsPath = Join-Path $repoRoot "AGENTS.md"
if (Test-Path -LiteralPath $agentsPath) {
    Write-Host "Se conserva AGENTS.md existente."
}
else {
    Copy-Item -LiteralPath $agentsTemplate -Destination $agentsPath
    Write-Host "Creado AGENTS.md."
}

Write-Host "Instalación completada."
Write-Host "Revisa y completa AGENTS.md y .agent/STATE.json."
Write-Host "Para Cursor, crea .cursorrules con instrucciones que incluyan AGENTS.md y .ai-core/core/."
Write-Host "Para Claude Code, crea CLAUDE.md con instrucciones que incluyan AGENTS.md y .ai-core/core/."
