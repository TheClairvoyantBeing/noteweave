#!/usr/bin/env python3
"""Script to download required machine learning checkpoints (Whisper and Qwen LLM) to AppData."""

import os
import sys
import urllib.request

# Ensure parent directory is in sys.path so we can import core modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.utils import get_app_data_dir

# LLM GGUF Checkpoint URL
QWEN_GGUF_URL = "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
QWEN_GGUF_FILENAME = "qwen2.5-3b-instruct-q4_k_m.gguf"


def download_progress_hook(count: int, block_size: int, total_size: int) -> None:
    """Helper callback to render a download progress bar in the terminal."""
    percent = int(count * block_size * 100 / total_size) if total_size > 0 else 0
    percent = min(100, percent)

    downloaded = count * block_size / (1024 * 1024)
    total = total_size / (1024 * 1024) if total_size > 0 else 0

    sys.stdout.write(
        f"\rDownloading: [{('=' * (percent // 2)):<50}] {percent}% ({downloaded:.1f}/{total:.1f} MB)"
    )
    sys.stdout.flush()


def download_models() -> None:
    """Downloads required models to the local models folder."""
    models_dir = get_app_data_dir() / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    dest_path = models_dir / QWEN_GGUF_FILENAME
    if dest_path.exists():
        print(f"Model already exists at: {dest_path}")
        print("Skipping download.")
        return

    print(f"Target destination: {dest_path}")
    print(f"Retrieving Qwen2.5-3B-Instruct-GGUF from: {QWEN_GGUF_URL}")

    try:
        # Download file with progress updates
        urllib.request.urlretrieve(
            QWEN_GGUF_URL, str(dest_path), reporthook=download_progress_hook
        )
        print("\nDownload complete successfully!")
    except Exception as e:
        print(f"\nError downloading model: {e}")
        # Clean up partial download if failed
        if dest_path.exists():
            dest_path.unlink()
        sys.exit(1)


if __name__ == "__main__":
    download_models()
