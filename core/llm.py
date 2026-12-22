"""Local LLM runner module utilizing llama-cpp-python for CPU inference."""

import logging
import os
from pathlib import Path
from typing import Any, cast

from llama_cpp import Llama

from core.utils import download_file_verified, get_app_data_dir

logger = logging.getLogger(__name__)
DEFAULT_MODEL_TIMEOUT_SECONDS = 60.0


class LlamaRunner:
    """Manages the local GGUF model lifecycle and chat completion generation."""

    def __init__(self, model_filename: str = "qwen2.5-3b-instruct-q4_k_m.gguf"):
        """Initializes the LlamaRunner.

        Args:
            model_filename (str): Name of GGUF model file in AppData models folder.
        """
        if not (isinstance(model_filename, str)):
            raise ValueError('Model filename must be a string')
        if not (model_filename.endswith('.gguf')):
            raise ValueError('Model must be a .gguf file')
        self.model_filename = model_filename
        self._llm: Any = None

    def _get_llm(self) -> Any:
        """Lazily loads the llama-cpp-python runner model instance.

        Returns:
            Llama: The instantiated llama-cpp-python model.
        """
        if self._llm is None:
            model_path = get_app_data_dir() / "models" / self.model_filename
            if not (isinstance(model_path, Path)):
                raise ValueError('Model path must be a Path object')
            if not model_path.exists():
                model_path.parent.mkdir(parents=True, exist_ok=True)
                url = (
                    "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/"
                    "qwen2.5-3b-instruct-q4_k_m.gguf"
                )
                expected_sha256 = os.environ.get("NOTEWEAVE_LLM_SHA256", "").strip()
                if not expected_sha256:
                    raise FileNotFoundError(
                        "Model file not found and NOTEWEAVE_LLM_SHA256 is required to verify automatic download."
                    )
                try:
                    download_file_verified(
                        url,
                        model_path,
                        expected_sha256=expected_sha256,
                        timeout=DEFAULT_MODEL_TIMEOUT_SECONDS,
                    )
                except Exception as e:
                    logger.warning("Automatic LLM model download failed: %s", e)
                    raise FileNotFoundError(
                        f"Model file not found and automatic download failed: {e}"
                    ) from e

            # Instantiates model on CPU with a context size of 2048 tokens
            self._llm = Llama(
                model_path=str(model_path),
                n_ctx=2048,
                n_threads=4,
                verbose=False,
            )
            if not (self._llm is not None):
                raise ValueError('Model initialization failed')
        return self._llm

    def generate_chat_response(self, messages: list[dict[str, str]]) -> str:
        """Generates a text completion from messages utilizing the local LLM.

        Args:
            messages (List[Dict[str, str]]): List of chat message dicts:
                [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]

        Returns:
            str: Trimmed generated response text.
        """
        if not (isinstance(messages, list)):
            raise ValueError('Messages must be a list')
        if not (len(messages) > 0):
            raise ValueError('Messages list cannot be empty')
        llm = self._get_llm()
        response = cast(
            dict[str, Any],
            llm.create_chat_completion(
                messages=cast(Any, messages),
                max_tokens=512,
                temperature=0.1,  # Grounded, deterministic output
            ),
        )
        if "choices" not in response:
            raise ValueError("Inference response must contain 'choices'")
        content = response["choices"][0]["message"].get("content")
        if not isinstance(content, str):
            raise ValueError("Inference response message content must be a string")
        return content.strip()
