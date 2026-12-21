"""Security regression tests for NoteWeave core service and downloads."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from core.main import app
from core.utils import download_file_verified

client = TestClient(app)


def test_transcribe_rejects_path_traversal() -> None:
    response = client.post("/transcribe", json={"audio_path": "../../etc/passwd.wav"})
    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "INVALID_AUDIO_PATH"


def test_transcribe_rejects_non_wav_extension() -> None:
    response = client.post("/transcribe", json={"audio_path": "audio/secret.txt"})
    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "UNSUPPORTED_AUDIO_FORMAT"


def test_rejects_cross_origin_mutation() -> None:
    response = client.post(
        "/notes",
        headers={"Origin": "https://untrusted.example"},
        json={"content": "blocked"},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["error"]["code"] == "FORBIDDEN_ORIGIN"


def test_download_file_verified_checks_sha256(tmp_path: Path) -> None:
    payload = b"noteweave-model-bytes"
    good_sha = hashlib.sha256(payload).hexdigest()

    class _FakeResponse:
        def __init__(self, data: bytes) -> None:
            self._data = data
            self._sent = False

        def read(self, _n: int = -1) -> bytes:
            if self._sent:
                return b""
            self._sent = True
            return self._data

        def __enter__(self) -> _FakeResponse:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    dest = tmp_path / "model.gguf"
    with patch("urllib.request.urlopen", return_value=_FakeResponse(payload)):
        download_file_verified("https://example.com/model.gguf", dest, expected_sha256=good_sha)
    assert dest.read_bytes() == payload

    bad_dest = tmp_path / "bad.gguf"
    with patch("urllib.request.urlopen", return_value=_FakeResponse(payload)):
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            download_file_verified(
                "https://example.com/bad.gguf",
                bad_dest,
                expected_sha256="0" * 64,
            )
    assert not bad_dest.exists()
