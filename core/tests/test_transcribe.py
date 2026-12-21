"""Unit tests for the transcription module."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.transcribe import AudioTranscriber


@patch("core.transcribe.WhisperModel")
def test_audio_transcription_mocked(
    mock_whisper_model: MagicMock, tmp_path: Path
) -> None:
    """Verifies AudioTranscriber consumes segments and formats outputs correctly."""
    # 1. Configure the mock model and segments
    mock_segment = MagicMock()
    mock_segment.start = 0.5
    mock_segment.end = 2.75
    mock_segment.text = " This is a test. "

    mock_model_instance = MagicMock()
    mock_model_instance.transcribe.return_value = ([mock_segment], None)
    mock_whisper_model.return_value = mock_model_instance

    transcriber = AudioTranscriber(model_size="base")

    # 2. Test FileNotFoundError for non-existent file
    bad_file = tmp_path / "missing.wav"
    with pytest.raises(FileNotFoundError):
        transcriber.transcribe(bad_file)

    # 3. Create dummy file to pass existence check and transcribe
    dummy_audio = tmp_path / "dummy.wav"
    dummy_audio.write_bytes(b"dummy")

    result = transcriber.transcribe(dummy_audio)

    # 4. Assert correctness of output structure and cleaning
    assert result["text"] == "This is a test."
    assert len(result["segments"]) == 1
    assert result["segments"][0]["start"] == 0.5
    assert result["segments"][0]["end"] == 2.75
    assert result["segments"][0]["text"] == "This is a test."
