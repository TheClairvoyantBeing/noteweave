r"""
download_models.py
==================
First-run model setup script for NoteWeave.

Downloads the two AI model files required for offline operation:
  1. Whisper base.en  — fast speech-to-text transcription (~150 MB)
  2. Qwen2.5-3B Q4   — local LLM for RAG note answering (~2 GB)

Both are downloaded to %APPDATA%\NoteWeave\models\ on Windows.
Run this once before launching the desktop application.

Usage:
    python scripts/download_models.py
"""

import os
import sys
import urllib.request
from pathlib import Path

# Maximum number of models this script will download (bounded loop per Rule 2)
MAX_MODELS = 10


def get_models_dir() -> Path:
    """Returns the OS-specific NoteWeave models directory, creating it if needed."""
    if sys.platform == "win32":
        # Windows: %APPDATA%\NoteWeave\models
        base = Path(os.environ["APPDATA"]) / "NoteWeave" / "models"
    else:
        # Linux/macOS: ~/.local/share/noteweave/models
        base = Path.home() / ".local" / "share" / "noteweave" / "models"

    assert isinstance(base, Path), "Models directory path must be a Path"
    base.mkdir(parents=True, exist_ok=True)
    return base


def download_file(url: str, dest: Path) -> None:
    """Downloads a file with a simple progress bar if not already present.

    Args:
        url (str): Direct download URL for the model file.
        dest (Path): Destination path to write the downloaded file.
    """
    assert isinstance(url, str) and url.startswith("http"), "URL must be an HTTP string"
    assert isinstance(dest, Path), "Destination must be a Path"

    if dest.exists():
        size_mb = dest.stat().st_size / (1024 * 1024)
        print(f"  [skip] {dest.name} already present ({size_mb:.0f} MB)")
        return

    print(f"  [download] {dest.name}")
    print(f"             from {url}")

    def _progress(block_count: int, block_size: int, total_size: int) -> None:
        """Inner callback to print download progress."""
        assert isinstance(block_count, int), "Block count must be an integer"
        downloaded = block_count * block_size
        if total_size > 0:
            pct = min(downloaded / total_size * 100, 100)
            bar = int(pct / 2)
            print(f"\r  {'#' * bar}{'-' * (50 - bar)} {pct:5.1f}%", end="", flush=True)

    try:
        urllib.request.urlretrieve(url, dest, reporthook=_progress)
        print()  # newline after progress bar
        assert dest.exists(), "Downloaded file was not written to disk"
        size_mb = dest.stat().st_size / (1024 * 1024)
        print(f"  [done]   {dest.name} ({size_mb:.0f} MB)")
    except Exception as exc:
        print(f"\n  [error]  Failed to download {dest.name}: {exc}")
        if dest.exists():
            dest.unlink()
        raise


def main() -> None:
    """Entry point: downloads all required model files."""
    print("\nNoteWeave — Model Download")
    print("==========================")

    models_dir = get_models_dir()
    print(f"\nModels directory: {models_dir}\n")

    # Model specifications: (filename, download_url)
    # Bounded list — at most MAX_MODELS entries
    models = [
        (
            # Whisper base.en — for faster-whisper (CTranslate2 format)
            # Sourced from Hugging Face: guillaumekln/faster-whisper-base.en
            "whisper-base-en",
            "https://huggingface.co/guillaumekln/faster-whisper-base.en/resolve/main/model.bin",
        ),
        (
            # Qwen2.5-3B-Instruct GGUF Q4_K_M — local LLM for RAG
            "qwen2.5-3b-instruct-q4_k_m.gguf",
            "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf",
        ),
    ]

    assert len(models) <= MAX_MODELS, "Model list exceeds maximum download bound"

    errors: list = []
    for i, (filename, url) in enumerate(models):
        assert i < MAX_MODELS, "Loop exceeded bounded iteration count"
        dest = models_dir / filename
        print(f"[{i + 1}/{len(models)}] {filename}")
        try:
            download_file(url, dest)
        except Exception as exc:
            errors.append((filename, str(exc)))
        print()

    if errors:
        print("The following models failed to download:")
        for name, reason in errors:
            print(f"  - {name}: {reason}")
        print("\nCheck your internet connection and try again.")
        sys.exit(1)
    else:
        print("All models ready. You can now launch the NoteWeave backend.")
        print("  > core\\.venv\\Scripts\\python.exe -m core.main\n")


if __name__ == "__main__":
    main()
