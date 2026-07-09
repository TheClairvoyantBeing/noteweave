"""Tests for the main entrypoint and health routes."""

from pathlib import Path
from unittest.mock import patch

from core.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health() -> None:
    """Verifies that the /health endpoint responds successfully."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("core.main.recorder")
def test_record_flow(mock_recorder: patch) -> None:
    """Verifies standard start and stop recording API endpoints."""
    # 1. Test start recording endpoint
    mock_recorder.start_recording.return_value = "mocked-session-id"
    response = client.post("/record/start")
    assert response.status_code == 200
    assert response.json() == {"session_id": "mocked-session-id"}

    # 2. Test stop recording endpoint
    mock_recorder.stop_recording.return_value = Path(
        "/dummy/appdata/audio/2026-07-09_14-32-01.wav"
    )
    response = client.post("/record/stop", json={"session_id": "mocked-session-id"})
    assert response.status_code == 200
    assert response.json() == {"audio_path": "audio/2026-07-09_14-32-01.wav"}


@patch("core.main.transcriber")
def test_transcribe_flow(mock_transcriber: patch) -> None:
    """Verifies the transcribe API endpoint with mocked output."""
    mock_transcriber.transcribe.return_value = {
        "text": "Hello world",
        "segments": [{"start": 0.0, "end": 2.5, "text": "Hello world"}],
    }
    response = client.post("/transcribe", json={"audio_path": "audio/dummy.wav"})
    assert response.status_code == 200
    assert response.json() == {
        "text": "Hello world",
        "segments": [{"start": 0.0, "end": 2.5, "text": "Hello world"}],
    }
