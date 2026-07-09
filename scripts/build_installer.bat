@echo off
REM ============================================================
REM  build_installer.bat ? Full NoteWeave production build
REM
REM  Steps:
REM    1. Build Python backend into noteweave-core.exe (PyInstaller)
REM    2. Copy exe to Tauri binaries/ folder
REM    3. Run `npx tauri build` to produce installer
REM    4. Move installer to installers\ folder at project root
REM
REM  Run from the project root (notebook\)
REM ============================================================

setlocal enabledelayedexpansion

set VENV_PYTHON=.venv\Scripts\python.exe
set CORE_DIR=core
set BINARY_NAME=noteweave-core
set TAURI_BINARIES=desktop\src-tauri\binaries
set INSTALLER_DIR=installers

echo.
echo  NoteWeave Production Build
echo  ==========================
echo.

REM ---- Step 1: Build Python backend ----
echo [1/4] Compiling Python backend to standalone exe (PyInstaller)...
echo       This will take 3-5 minutes on first run.
echo.

if not exist "%VENV_PYTHON%" (
    echo [ERROR] Python venv not found at %VENV_PYTHON%
    echo         Run scripts\install_windows.bat first.
    pause
    exit /b 1
)

pushd %CORE_DIR%
..\%VENV_PYTHON% -m PyInstaller noteweave_core.spec --noconfirm --clean
if ERRORLEVEL 1 (
    echo [ERROR] PyInstaller build failed.
    popd
    pause
    exit /b 1
)
popd

echo.
echo [1/4] Backend compiled.

REM ---- Step 2: Copy exe to Tauri binaries folder ----
echo [2/4] Copying %BINARY_NAME%.exe to Tauri binaries folder...

if not exist "%TAURI_BINARIES%" mkdir "%TAURI_BINARIES%"

REM Tauri sidecar filename must include the target triple
copy /Y "core\dist\%BINARY_NAME%.exe" "%TAURI_BINARIES%\%BINARY_NAME%-x86_64-pc-windows-msvc.exe"
if ERRORLEVEL 1 (
    echo [ERROR] Failed to copy binary to %TAURI_BINARIES%
    pause
    exit /b 1
)

echo [2/4] Binary in place.

REM ---- Step 3: Build Tauri installer ----
echo [3/4] Building Tauri desktop installer...
echo       This will take 2-5 minutes.
echo.

pushd desktop
call npx tauri build
if ERRORLEVEL 1 (
    echo [ERROR] Tauri build failed.
    popd
    pause
    exit /b 1
)
popd

echo.
echo [3/4] Tauri installer built.

REM ---- Step 4: Move installers to project-root installers\ ----
echo [4/4] Moving installers to %INSTALLER_DIR%\...

if not exist "%INSTALLER_DIR%" mkdir "%INSTALLER_DIR%"

if exist "desktop\src-tauri\target\release\bundle\nsis\*.exe" (
    move /Y "desktop\src-tauri\target\release\bundle\nsis\*.exe" "%INSTALLER_DIR%\"
    echo       NSIS setup wizard moved.
)

if exist "desktop\src-tauri\target\release\bundle\msi\*.msi" (
    move /Y "desktop\src-tauri\target\release\bundle\msi\*.msi" "%INSTALLER_DIR%\"
    echo       MSI installer moved.
)

echo.
echo  Build complete!
echo  Installers are in: %INSTALLER_DIR%\
echo.
dir /b "%INSTALLER_DIR%"
echo.
pause
