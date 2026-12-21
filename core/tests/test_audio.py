"""Unit tests for the audio recording module."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from core.audio import AudioRecorder


@patch("core.audio.sd.InputStream")
def test_audio_recorder_lifecycle(mock_input_stream: MagicMock, tmp_path: Path) -> None:
    """Verifies starting, writing chunks, and stopping the AudioRecorder successfully."""
    recorder = AudioRecorder(sample_rate=16000)

    # 1. Start recording
    session_id = recorder.start_recording()
    assert session_id is not None
    assert recorder.recording is True
    assert recorder.session_id == session_id

    # 2. Simulate audio data callback
    # Create 1 second of silent audio data
    simulated_data = np.zeros((16000, 1), dtype=np.float32)
    recorder._callback(simulated_data, 16000, {}, None)

    # 3. Ensure double recording raises ValueError
    with pytest.raises(ValueError, match="Recording already in progress"):
        recorder.start_recording()

    # 4. Ensure stopping with bad session ID fails
    with pytest.raises(ValueError, match="Session ID mismatch"):
        recorder.stop_recording("invalid-session-id", tmp_path)

    # 5. Stop and save recording
    file_path = recorder.stop_recording(session_id, tmp_path)
    assert file_path.exists()
    assert file_path.suffix == ".wav"
    assert recorder.recording is False
    assert recorder.stream is None

    # 6. Ensure double stopping fails
    with pytest.raises(ValueError, match="No recording in progress"):
        recorder.stop_recording(session_id, tmp_path)
