from fastapi import APIRouter
from schemas.chat import ChatRequest
from services.rag import chat as rag_chat

router = APIRouter()

@router.post("/chat")
async def chat(request : ChatRequest):

    return await rag_chat(
        request.session_id,
        request.message
    )

    