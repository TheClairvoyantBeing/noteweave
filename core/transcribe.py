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
        if not (isinstance(model_size, str)):
            raise ValueError('Model size must be a string')
        if not (model_size in ('tiny', 'base', 'small', 'medium', 'large')):
            raise ValueError('Unsupported model size')
        self.model_size = model_size
        self._model = None

    def _get_model(self) -> WhisperModel:
        """Lazily loads and returns the WhisperModel instance.

        Returns:
            WhisperModel: Loaded Whisper model.
        """
        if self._model is None:
            download_dir = get_app_data_dir() / "models"
            if not (isinstance(download_dir, Path)):
                raise ValueError('Download directory must be a Path')
            download_dir.mkdir(parents=True, exist_ok=True)
            # Run inference on CPU, using int8 quantization to optimize footprint and speed
            self._model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8",
                download_root=str(download_dir),
            )
            if not (self._model is not None):
                raise ValueError('Failed to load WhisperModel')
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
        if not (isinstance(audio_path, Path)):
            raise ValueError('Coerced audio path must be a Path')
        if not (audio_path.suffix == '.wav'):
            raise ValueError('NoteWeave transcription requires WAV files')
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        model = self._get_model()
        segments, _ = model.transcribe(str(audio_path), beam_size=5)

        result_segments = []
        full_text = []

        # Consume the generator to retrieve transcripts
        # Pre-set a fixed loop bound limit (Rule 2) of 1000 segments to prevent infinite execution.
        MAX_SEGMENTS = 1000
        for i, segment in enumerate(segments):
            if not (i < MAX_SEGMENTS):
                raise ValueError('Exceeded maximum segment threshold limit')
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
