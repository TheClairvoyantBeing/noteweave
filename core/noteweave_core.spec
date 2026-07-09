# noteweave_core.spec
# =====================
# PyInstaller build specification for the NoteWeave Python backend.
# Produces a single-file noteweave-core.exe for Windows.
#
# Usage:
#   python -m PyInstaller noteweave_core.spec
#
# Output: dist/noteweave-core/noteweave-core.exe
# (copy this into desktop/src-tauri/binaries/ before running `npx tauri build`)

import sys
import os
from pathlib import Path

# All source files live under core/
core_dir = Path(SPECPATH)

block_cipher = None

a = Analysis(
    # Entry point: runs the FastAPI/uvicorn server
    [str(core_dir / "main.py")],
    pathex=[str(core_dir)],
    binaries=[],
    # Pull in required data files — model files are NOT bundled;
    # they are downloaded at first run to %APPDATA%\NoteWeave\models\
    datas=[],
    hiddenimports=[
        # FastAPI and ASGI
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "fastapi",
        "starlette",
        # Audio
        "sounddevice",
        "_sounddevice_data",
        # Whisper / faster-whisper
        "faster_whisper",
        "ctranslate2",
        # Embeddings
        "sentence_transformers",
        "chromadb",
        "chromadb.api.segment",
        "chromadb.segment.impl.vector.local_persistent_hnsw",
        # LLM
        "llama_cpp",
        # Core modules (explicit, to prevent import analysis misses)
        "core.audio",
        "core.db",
        "core.embeddings",
        "core.graph",
        "core.links",
        "core.llm",
        "core.notes",
        "core.transcribe",
        "core.utils",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        # Exclude development tools from the production binary
        "pytest",
        "black",
        "ruff",
        "isort",
        "pre_commit",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="noteweave-core",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,        # UPX compression skipped — causes false AV positives
    console=True,     # Keep console for log output during development
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # Produce a single self-contained .exe (no unpacking required)
    onefile=True,
)
