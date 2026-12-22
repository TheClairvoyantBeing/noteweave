"""Knowledge graph and manual link routes for NoteWeave."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from core.graph import generate_graph
from core.links import create_link, delete_link

router = APIRouter()


class LinkCreateRequest(BaseModel):
    source_id: str
    target_id: str
    reason: str = "manual"


@router.get("/graph", status_code=status.HTTP_200_OK)
def get_graph_endpoint(tag: str | None = None, since: int | None = None) -> dict:
    """Returns the dynamic knowledge graph matching optional filters."""
    if tag is not None and not isinstance(tag, str):
        raise ValueError("Tag parameter must be a string")
    if since is not None and not isinstance(since, int):
        raise ValueError("Since parameter must be an integer")
    try:
        res = generate_graph(tag=tag, since=since)
        if not isinstance(res, dict):
            raise ValueError("Graph output must be a dict")
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@router.post("/links", status_code=status.HTTP_201_CREATED)
def create_link_endpoint(req: LinkCreateRequest) -> dict:
    """Creates an explicit manual note relationship link."""
    if not isinstance(req.source_id, str) or not isinstance(req.target_id, str):
        raise ValueError("Source and target IDs must be strings")
    try:
        res = create_link(req.source_id, req.target_id, req.reason)
        if not isinstance(res, dict):
            raise ValueError("Created link must be a dict")
        return res
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@router.delete("/links/{link_id}", status_code=status.HTTP_200_OK)
def delete_link_endpoint(link_id: str) -> dict:
    """Removes a note relationship link."""
    if not isinstance(link_id, str) or not link_id:
        raise ValueError("Link ID parameter cannot be empty")
    if not delete_link(link_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Link {link_id} not found",
                }
            },
        )
    return {"deleted": True}
