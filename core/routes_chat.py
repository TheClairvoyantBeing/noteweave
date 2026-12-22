"""RAG query and grounded chat routes for NoteWeave."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from core.notes import get_note

router = APIRouter()
RAG_SIMILARITY_THRESHOLD = 0.72


class QueryRequest(BaseModel):
    question: str


def _retrieve_rag_context(question: str) -> tuple[str, list[str]]:
    """Retrieve and format note context for RAG."""
    from core import main as core_main

    if not isinstance(question, str) or not question:
        raise ValueError("Question must be a non-empty string")

    query_embedding = core_main.embedding_manager.get_embedding(question)
    if not isinstance(query_embedding, list):
        raise ValueError("Embedding output must be a list")

    matches = core_main.vector_store.query_similar_notes(query_embedding, limit=5)
    if not isinstance(matches, list):
        raise ValueError("Matches must be a list")

    filtered_matches = [
        m for m in matches if (1.0 - m["distance"]) >= RAG_SIMILARITY_THRESHOLD
    ]

    context_blocks: list[str] = []
    source_note_ids: list[str] = []
    for match in filtered_matches:
        note_id = match["id"]
        note = get_note(note_id)
        if note and not note.get("is_deleted", 0):
            title = note.get("title") or "Untitled Note"
            content = note.get("content", "")
            context_blocks.append(f"Note (Title: {title}):\n{content}")
            source_note_ids.append(note_id)

    return "\n\n".join(context_blocks), source_note_ids


def _generate_rag_answer(question: str, context: str) -> str:
    """Query the local LLM with retrieved notes context."""
    from core import main as core_main

    if not isinstance(question, str) or not isinstance(context, str):
        raise ValueError("Question and context must be strings")

    messages = [
        {
            "role": "system",
            "content": (
                "You are NoteWeave, a helpful personal notes assistant. "
                "Answer the user's question using ONLY the provided notes context. "
                "Ensure your answer is directly supported by the notes context, and do not use outside knowledge. "
                "If the notes context does not contain the answer, say 'No relevant notes found.'"
            ),
        },
        {
            "role": "user",
            "content": f"Notes Context:\n{context}\n\nQuestion: {question}\nAnswer:",
        },
    ]

    answer = core_main.llm_runner.generate_chat_response(messages)
    if not isinstance(answer, str):
        raise ValueError("Inference answer must be a string")
    return answer


@router.post("/query", status_code=status.HTTP_200_OK)
def query_rag_pipeline(req: QueryRequest) -> dict:
    """Queries the local RAG pipeline retrieving context from ChromaDB and SQLite."""
    if not isinstance(req.question, str):
        raise ValueError("Question parameter must be a string")

    try:
        context_text, source_note_ids = _retrieve_rag_context(req.question)
        if not context_text:
            return {
                "answer": "No relevant notes found.",
                "source_note_ids": [],
                "confidence": "no_match",
            }

        answer = _generate_rag_answer(req.question, context_text)
        if "no relevant notes found" in answer.lower():
            return {
                "answer": "No relevant notes found.",
                "source_note_ids": [],
                "confidence": "no_match",
            }

        return {
            "answer": answer,
            "source_note_ids": source_note_ids,
            "confidence": "grounded",
        }
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "MODEL_NOT_FOUND", "message": str(e)}},
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e
