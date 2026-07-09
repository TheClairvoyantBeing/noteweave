"""Local LLM runner module utilizing llama-cpp-python for CPU inference."""

from pathlib import Path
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
        assert isinstance(model_filename, str), "Model filename must be a string"
        assert model_filename.endswith(".gguf"), "Model must be a .gguf file"
        self.model_filename = model_filename
        self._llm = None

    def _get_llm(self) -> Llama:
        """Lazily loads the llama-cpp-python runner model instance.

        Returns:
            Llama: The instantiated llama-cpp-python model.
        """
        if self._llm is None:
            model_path = get_app_data_dir() / "models" / self.model_filename
            assert isinstance(model_path, Path), "Model path must be a Path object"
            if not model_path.exists():
                model_path.parent.mkdir(parents=True, exist_ok=True)
                url = (
                    "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/"
                    "qwen2.5-3b-instruct-q4_k_m.gguf"
                )
                import urllib.request

                try:
                    urllib.request.urlretrieve(url, model_path)
                except Exception as e:
                    if model_path.exists():
                        try:
                            model_path.unlink()
                        except OSError:
                            pass
                    raise FileNotFoundError(
                        f"Model file not found and automatic download failed: {e}"
                    )

            # Instantiates model on CPU with a context size of 2048 tokens
            self._llm = Llama(
                model_path=str(model_path),
                n_ctx=2048,
                n_threads=4,
                verbose=False,
            )
            assert self._llm is not None, "Model initialization failed"
        return self._llm

    def generate_chat_response(self, messages: List[Dict[str, str]]) -> str:
        """Generates a text completion from messages utilizing the local LLM.

        Args:
            messages (List[Dict[str, str]]): List of chat message dicts:
                [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]

        Returns:
            str: Trimmed generated response text.
        """
        assert isinstance(messages, list), "Messages must be a list"
        assert len(messages) > 0, "Messages list cannot be empty"
        llm = self._get_llm()
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=512,
            temperature=0.1,  # Grounded, deterministic output
        )
        assert "choices" in response, "Inference response must contain 'choices'"
        return response["choices"][0]["message"]["content"].strip()
