@echo off
REM ============================================================
REM  install_windows.bat ? First-time setup for NoteWeave core
REM  Run this once from the project root before launching the app.
REM  Creates a Python virtual environment and installs all deps.
REM ============================================================

echo.
echo  NoteWeave ? Windows Setup
echo  ===========================
echo.

REM 1. Check Python
python --version >nul 2>&1
IF ERRORLEVEL 1 (
    echo [ERROR] Python 3.11+ is required but not found.
    echo         Download from: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM 2. Create venv inside core/
cd core
IF NOT EXIST .venv (
    echo [1/4] Creating Python virtual environment in core/.venv ...
    python -m venv .venv
) ELSE (
    echo [1/4] Virtual environment already exists. Skipping.
)

REM 3. Upgrade pip silently
echo [2/4] Upgrading pip ...
.venv\Scripts\pip.exe install --upgrade pip --quiet

REM 4. Install all Python dependencies from pyproject.toml
echo [3/4] Installing Python dependencies (this may take a few minutes) ...
REM sounddevice ships with a bundled PortAudio on Windows via its binary wheel.
REM Install in editable mode so 'python -m core.main' works from anywhere.
.venv\Scripts\pip.exe install -e ".[dev]" --quiet

IF ERRORLEVEL 1 (
    echo [ERROR] Dependency installation failed. Check the output above.
    pause
    exit /b 1
)

echo [4/4] Done.
echo.
echo  Next step: run scripts\download_models.bat to fetch AI model weights.
echo  Then launch the backend: core\.venv\Scripts\python.exe -m core.main
echo.
pause
