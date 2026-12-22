"""Audio recording module using sounddevice to capture mic input locally."""

import logging
import threading
import time
import types
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)
sd: Any
try:
    import sounddevice as _sd

    sd = _sd
except Exception as exc:
    logger.warning("sounddevice unavailable (headless/no audio device): %s", exc)
    sd = types.SimpleNamespace(InputStream=None, CallbackFlags=Any)


class AudioRecorder:
    """Manages recording state and captures audio in a thread-safe manner."""

    def __init__(self, sample_rate: int = 16000):
        """Initializes the AudioRecorder with default settings.

        Args:
            sample_rate (int): The sample rate in Hz for recording. Defaults to 16000.
        """
        if not (isinstance(sample_rate, int)):
            raise ValueError('Sample rate must be an integer')
        if not (sample_rate > 0):
            raise ValueError('Sample rate must be positive')
        self.sample_rate = sample_rate
        self.recording = False
        self.audio_data: list[np.ndarray] = []
        self.stream: Any = None
        self.session_id: str | None = None
        self.lock = threading.Lock()

    def _callback(
        self, indata: np.ndarray, frames: int, time_info: dict, status: Any
    ) -> None:
        """Internal callback for sounddevice InputStream to collect audio buffers."""
        if not (isinstance(indata, np.ndarray)):
            raise ValueError('Input data must be a numpy array')
        if not (isinstance(frames, int)):
            raise ValueError('Frames must be an integer')
        if status:
            print(f"sounddevice status callback warning: {status}", flush=True)
        self.audio_data.append(indata.copy())

    def start_recording(self) -> str:
        """Starts recording audio from default input device.

        Returns:
            str: Unique session ID representing this recording.

        Raises:
            ValueError: If a recording session is already active.
        """
        with self.lock:
            if self.recording:
                raise ValueError("Recording already in progress")

            self.recording = True
            self.audio_data = []
            self.session_id = str(uuid.uuid4())

            if sd.InputStream is None:
                raise RuntimeError("Audio recording unavailable: sounddevice/PortAudio not initialized")
            # Configure mono 16kHz stream (standard input format for Whisper)
            self.stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                callback=self._callback,
                dtype="float32",
            )
            if not (self.stream is not None):
                raise ValueError('Sounddevice stream instantiation failed')
            self.stream.start()
            if self.recording is not True:
                raise ValueError('Recorder should be in recording state')
            return self.session_id

    def stop_recording(self, session_id: str, output_dir: Path) -> Path:
        """Stops the active recording session and writes data to a WAV file.

        Args:
            session_id (str): The active session ID that was returned from start_recording.
            output_dir (Path): The directory path where the WAV file should be written.

        Returns:
            Path: The absolute path to the written WAV file.

        Raises:
            ValueError: If no session is active or session_id does not match.
        """
        if not (isinstance(session_id, str)):
            raise ValueError('Session ID parameter must be a string')
        if not (isinstance(output_dir, Path)):
            raise ValueError('Output directory must be a Path object')

        with self.lock:
            if not self.recording:
                raise ValueError("No recording in progress")
            if self.session_id != session_id:
                raise ValueError("Session ID mismatch")

            self.recording = False
            self.stream.stop()
            self.stream.close()
            self.stream = None

            if self.recording is not False:
                raise ValueError('Recorder state should be stopped')
            if self.stream is not None:
                raise ValueError('Recorder stream should be uninstantiated')

            if not self.audio_data:
                raise ValueError("No audio data was captured during this session")

            # Concatenate chunks into a single numpy array
            full_audio = np.concatenate(self.audio_data, axis=0)

            # Write WAV file to output directory
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
            file_path = output_dir / f"{timestamp}.wav"

            # Convert float32 [-1.0, 1.0] to int16 [-32768, 32767]
            audio_int16 = (np.clip(full_audio, -1.0, 1.0) * 32767).astype(np.int16)

            with wave.open(str(file_path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_int16.tobytes())

            if not (file_path.exists()):
                raise ValueError('WAV file was not successfully written to disk')
            return file_path
