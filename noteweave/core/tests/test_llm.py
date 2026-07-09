"""Unit tests for the local LLM runner module."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from core.llm import LlamaRunner


@patch("core.llm.Llama")
@patch("core.llm.get_app_data_dir")
def test_llama_runner_lifecycle(
    mock_get_app_data_dir: MagicMock, mock_llama: MagicMock, tmp_path: Path
) -> None:
    """Verifies LLM loading check, n_threads context setup, and generation mocking."""
    # Configure mock AppData path and GGUF mock file presence
    mock_get_app_data_dir.return_value = tmp_path
    mock_model_file = tmp_path / "models" / "qwen2.5-3b-instruct-q4_k_m.gguf"
    mock_model_file.parent.mkdir(parents=True, exist_ok=True)
    mock_model_file.touch()

    # Configure Llama completion mocked output dictionary
    mock_llm_instance = MagicMock()
    mock_llm_instance.create_chat_completion.return_value = {
        "choices": [
            {"message": {"content": "  Mocked grounded local model response.  "}}
        ]
    }
    mock_llama.return_value = mock_llm_instance

    runner = LlamaRunner()
    response = runner.generate_chat_response(
        [{"role": "user", "content": "Tell me about my meetings."}]
    )

    # Asserts
    assert response == "Mocked grounded local model response."
    mock_llama.assert_called_once_with(
        model_path=str(mock_model_file),
        n_ctx=2048,
        n_threads=4,
        verbose=False,
    )
