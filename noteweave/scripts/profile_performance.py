"""Script to profile audio transcription, vector embeddings, and LLM throughput performance on local hardware."""

import struct
import sys
import time
import wave
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core.embeddings import EmbeddingManager
from core.llm import LlamaRunner
from core.transcribe import AudioTranscriber


def create_silent_wav(path: Path, duration: int = 10, sample_rate: int = 16000) -> None:
    """Generates a 16-bit mono silent WAV file for transcription testing.

    Args:
        path (Path): Path to output WAV.
        duration (int): Duration in seconds.
        sample_rate (int): Sampling rate in Hz.
    """
    num_frames = duration * sample_rate
    # Write silent frames (signed 16-bit short value 0)
    data = struct.pack("<" + "h" * num_frames, *([0] * num_frames))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(data)


def profile() -> None:
    """Runs performance profiling and outputs latencies."""
    print("--- NoteWeave Local Hardware Profiling ---")

    # 1. Embeddings profiling
    print("1. Profiling SentenceTransformers Embeddings (all-MiniLM-L6-v2)...")
    em_manager = EmbeddingManager()

    # Warmup
    em_manager.get_embedding("Warmup query")

    start = time.time()
    for _ in range(5):
        em_manager.get_embedding("NoteWeave is a premium local-first notes editor.")
    embedding_duration = (time.time() - start) / 5
    print(f"   -> Average embedding latency: {embedding_duration * 1000:.2f} ms")

    # 2. Whisper transcription profiling
    print("2. Profiling Whisper Speech-to-Text...")
    temp_wav = Path(__file__).parent / "temp_profile.wav"
    create_silent_wav(temp_wav, duration=10)

    transcriber = AudioTranscriber()

    # Warmup
    transcriber.transcribe(str(temp_wav))

    start = time.time()
    transcriber.transcribe(str(temp_wav))
    whisper_duration = time.time() - start

    # Cleanup temp file
    if temp_wav.exists():
        temp_wav.unlink()

    print(f"   -> 10-second audio transcription time: {whisper_duration:.2f} s")
    print(f"   -> Projected 1-minute transcription time: {whisper_duration * 6:.2f} s")

    # 3. LLM Profiling
    print("3. Profiling LLM Token Generation throughput (Qwen2.5-3B-Instruct)...")
    from core.utils import get_app_data_dir

    llm_runner = LlamaRunner()
    model_path = get_app_data_dir() / "models" / llm_runner.model_filename

    if model_path.exists():
        start = time.time()
        # Clean chat completion messages format
        messages = [
            {
                "role": "system",
                "content": "You are a helpful assistant. Use context: NoteWeave is a secure local offline note-taking app.",
            },
            {"role": "user", "content": "What is NoteWeave?"},
        ]
        res = llm_runner.generate_chat_response(messages)
        llm_duration = time.time() - start
        word_count = len(res.split())
        token_count = int(word_count * 1.3)  # Approximate tokens count
        tps = token_count / llm_duration if llm_duration > 0 else 0
        print(f"   -> Generated: '{res}'")
        print(f"   -> Generation latency: {llm_duration:.2f} s ({token_count} tokens)")
        print(f"   -> Tokens per second throughput: {tps:.2f} tok/sec")
    else:
        print(
            "   -> Skipping LLM throughput: Model weights not found in local AppData."
        )


if __name__ == "__main__":
    profile()
