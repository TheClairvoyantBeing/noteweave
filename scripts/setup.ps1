# setup.ps1 — NoteWeave environment setup script for Windows
# Set execution policy if needed: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

$ScriptDir = $PSScriptRoot
$ProjectRoot = Split-Path -Parent $ScriptDir

Write-Host "Setting up NoteWeave development environment..." -ForegroundColor Cyan
Write-Host "Project root: $ProjectRoot" -ForegroundColor Gray

# Check python version
$PythonCmd = "python"
try {
    $VersionString = & $PythonCmd --version 2>&1
    Write-Host "Using python: $VersionString" -ForegroundColor Gray
} catch {
    Write-Error "Python is not installed or not in PATH."
    Exit 1
}

# Create virtual environment
$VenvPath = Join-Path $ProjectRoot ".venv"
if (-not (Test-Path $VenvPath)) {
    Write-Host "Creating virtual environment at $VenvPath..." -ForegroundColor Yellow
    & $PythonCmd -m venv $VenvPath
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create virtual environment."
        Exit 1
    }
} else {
    Write-Host "Virtual environment already exists at $VenvPath." -ForegroundColor Gray
}

# Determine pip/python paths inside venv
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$VenvPip = Join-Path $VenvPath "Scripts\pip.exe"

# Upgrade pip
Write-Host "Upgrading pip..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to upgrade pip."
    Exit 1
}

# Install dependencies in editable mode
$CoreDir = Join-Path $ProjectRoot "core"
Write-Host "Installing dependencies from core/pyproject.toml in editable mode..." -ForegroundColor Yellow
& $VenvPip install -e "$CoreDir[dev]"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install dependencies."
    Exit 1
}

# Install pre-commit hooks
$PreCommitCmd = Join-Path $VenvPath "Scripts\pre-commit.exe"
$GitRoot = (git rev-parse --show-toplevel).Trim()
Write-Host "Git repository root: $GitRoot" -ForegroundColor Gray

Write-Host "Installing pre-commit hooks..." -ForegroundColor Yellow
Push-Location $GitRoot
& $PreCommitCmd install
$PreCommitExit = $LASTEXITCODE
Pop-Location
if ($PreCommitExit -ne 0) {
    Write-Warning "Failed to install pre-commit hooks."
} else {
    Write-Host "Pre-commit hooks installed successfully." -ForegroundColor Green
}

Write-Host "`nSetup complete!" -ForegroundColor Green
Write-Host "To activate the virtual environment, run:" -ForegroundColor Green
Write-Host "    .venv\Scripts\Activate.ps1" -ForegroundColor Cyan
Write-Host "To run the FastAPI core service:" -ForegroundColor Green
Write-Host "    uvicorn main:app --reload" -ForegroundColor Cyan
