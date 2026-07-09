"""Transcription module wrapping faster-whisper to transcribe WAV files on CPU."""

from pathlib import Path
from typing import Union

from core.utils import get_app_data_dir
from faster_whisper import WhisperModel


class AudioTranscriber:
    """Manages Whisper model loading and coordinates audio file transcription."""

    def __init__(self, model_size: str = "base"):
        """Initializes the AudioTranscriber.

        Args:
            model_size (str): The size of the Whisper model checkpoint (e.g. 'base', 'tiny').
        """
        self.model_size = model_size
        self._model = None

    def _get_model(self) -> WhisperModel:
        """Lazily loads and returns the WhisperModel instance.

        Returns:
            WhisperModel: Loaded Whisper model.
        """
        if self._model is None:
            download_dir = get_app_data_dir() / "models"
            download_dir.mkdir(parents=True, exist_ok=True)
            # Run inference on CPU, using int8 quantization to optimize footprint and speed
            self._model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8",
                download_root=str(download_dir),
            )
        return self._model

    def transcribe(self, audio_path: Union[str, Path]) -> dict:
        """Transcribes the target audio file.

        Args:
            audio_path (Path): Path to the WAV audio file.

        Returns:
            dict: {"text": "full transcript", "segments": [{"start": ..., "end": ..., "text": ...}]}.

        Raises:
            FileNotFoundError: If the target audio file does not exist.
        """
        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        model = self._get_model()
        segments, _ = model.transcribe(str(audio_path), beam_size=5)

        result_segments = []
        full_text = []

        # Consume the generator to retrieve transcripts
        for segment in segments:
            clean_text = segment.text.strip()
            if clean_text:
                result_segments.append(
                    {
                        "start": round(segment.start, 2),
                        "end": round(segment.end, 2),
                        "text": clean_text,
                    }
                )
                full_text.append(clean_text)

        return {"text": " ".join(full_text), "segments": result_segments}
