from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionFactory
from app.core.security import decode_access_token
from app.models.conversation import Channel
from app.repositories.users import UserRepository
from app.services.llm import build_ai_provider
from app.services.orchestrator import ConversationOrchestrator

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket, token: str = Query(...)) -> None:
    await websocket.accept()
    try:
        user_id = decode_access_token(token)
    except Exception:
        await websocket.close(code=4401, reason="Invalid token")
        return

    async with AsyncSessionFactory() as session:
        user = await UserRepository(session).get_by_id(user_id)
        if user is None:
            await websocket.close(code=4401, reason="User not found")
            return
        orchestrator = ConversationOrchestrator(session, build_ai_provider())
        try:
            while True:
                payload = await websocket.receive_json()
                conversation_id = (
                    UUID(payload["conversation_id"]) if payload.get("conversation_id") else None
                )
                async for event in orchestrator.stream_response(
                    user_id=user.id,
                    message=payload["message"],
                    conversation_id=conversation_id,
                    channel=Channel.WEBSOCKET,
                    use_tools=payload.get("use_tools", True),
                    use_rag=payload.get("use_rag", True),
                    metadata=payload.get("metadata", {}),
                ):
                    await websocket.send_json(event)
        except WebSocketDisconnect:
            return
