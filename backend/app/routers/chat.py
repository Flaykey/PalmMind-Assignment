from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import getdb
from schemas.chat import ChatRequest
from services.rag import handle_message

router = APIRouter()

@router.post("/chat")
async def chat_endpoint(
    request: ChatRequest,
    db: Session = Depends(getdb)
):
    return await handle_message(
        session_id=request.session_id,
        message=request.message,
        db=db
    )