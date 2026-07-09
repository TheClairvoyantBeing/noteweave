"""Local LLM runner module utilizing llama-cpp-python for CPU inference."""

from typing import Dict, List

from core.utils import get_app_data_dir
from llama_cpp import Llama


class LlamaRunner:
    """Manages the local GGUF model lifecycle and chat completion generation."""

    def __init__(self, model_filename: str = "qwen2.5-3b-instruct-q4_k_m.gguf"):
        """Initializes the LlamaRunner.

        Args:
            model_filename (str): Name of GGUF model file in AppData models folder.
        """
        self.model_filename = model_filename
        self._llm = None

    def _get_llm(self) -> Llama:
        """Lazily loads the llama-cpp-python runner model instance.

        Returns:
            Llama: The instantiated llama-cpp-python model.
        """
        if self._llm is None:
            model_path = get_app_data_dir() / "models" / self.model_filename
            if not model_path.exists():
                raise FileNotFoundError(
                    f"Model file not found at: {model_path}. "
                    "Run 'python scripts/download_models.py' first."
                )

            # Instantiates model on CPU with a context size of 2048 tokens
            self._llm = Llama(
                model_path=str(model_path),
                n_ctx=2048,
                n_threads=4,
                verbose=False,
            )
        return self._llm

    def generate_chat_response(self, messages: List[Dict[str, str]]) -> str:
        """Generates a text completion from messages utilizing the local LLM.

        Args:
            messages (List[Dict[str, str]]): List of chat message dicts:
                [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]

        Returns:
            str: Trimmed generated response text.
        """
        llm = self._get_llm()
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=512,
            temperature=0.1,  # Grounded, deterministic output
        )
        return response["choices"][0]["message"]["content"].strip()
