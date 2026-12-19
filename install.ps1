# One-line installer for data-analyst-agent-skills (Windows PowerShell)
# Usage:
#   irm https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.ps1 | iex
# Optional:
#   $env:ANALYST_CLIENT = "all"; irm https://raw.githubusercontent.com/kmtalha/data-analyst-agent-skills/main/install.ps1 | iex

$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/kmtalha/data-analyst-agent-skills.git"
$InstallDir = if ($env:ANALYST_INSTALL_DIR) { $env:ANALYST_INSTALL_DIR } else { Join-Path $HOME ".data-analyst-agent-skills" }
$Client = if ($env:ANALYST_CLIENT) { $env:ANALYST_CLIENT } else { "antigravity" }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git is required but was not found on PATH. Install Git first: https://git-scm.com/downloads"
}

$PythonCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $PythonCmd = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $PythonCmd = "py"
} else {
    throw "Python 3.10+ is required but was not found on PATH. Install Python first: https://www.python.org/downloads/"
}

Write-Host ""
Write-Host "=== Installing data-analyst-agent-skills ===" -ForegroundColor Cyan
Write-Host "Install path : $InstallDir"
Write-Host "Target client: $Client"
Write-Host ""

if (Test-Path (Join-Path $InstallDir ".git")) {
    Write-Host "[1/2] Updating existing installation..."
    & git -C $InstallDir pull --ff-only
    if ($LASTEXITCODE -ne 0) { throw "Failed to update repository in $InstallDir" }
} else {
    Write-Host "[1/2] Cloning repository..."
    & git clone $RepoUrl $InstallDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to clone $RepoUrl" }
}

$SetupScript = Join-Path $InstallDir "scripts\setup_mcp.py"
Write-Host "[2/2] Setting up MCP server & installing skills..."
if ($PythonCmd -eq "py") {
    & py -3 $SetupScript --client $Client --install-skills
} else {
    & python $SetupScript --client $Client --install-skills
}
if ($LASTEXITCODE -ne 0) { throw "Setup script failed." }

Write-Host ""
Write-Host "[DONE] data-analyst-agent-skills is installed!" -ForegroundColor Green
Write-Host "Open a new chat in any workspace and start analyzing your data."
