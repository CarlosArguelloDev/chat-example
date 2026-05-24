from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import ORJSONResponse, StreamingResponse

from app.api.deps import AIDep, RedisDep, SessionDep, UserDep
from app.middleware.rate_limit import RateLimiter
from app.models.conversation import Channel
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.orchestrator import ConversationOrchestrator, encode_sse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("")
async def chat(
    payload: ChatRequest,
    request: Request,
    session: SessionDep,
    redis: RedisDep,
    user: UserDep,
    ai_provider: AIDep,
) -> StreamingResponse | ORJSONResponse:
    await RateLimiter(redis).check(request, user_key=str(user.id))
    orchestrator = ConversationOrchestrator(session, ai_provider)

    if payload.stream:
        async def events():
            async for event in orchestrator.stream_response(
                user_id=user.id,
                message=payload.message,
                conversation_id=payload.conversation_id,
                channel=Channel(payload.channel.value),
                use_tools=payload.use_tools,
                use_rag=payload.use_rag,
                metadata=payload.metadata,
            ):
                yield encode_sse(event)

        return StreamingResponse(events(), media_type="text/event-stream")

    result = await orchestrator.respond(
        user_id=user.id,
        message=payload.message,
        conversation_id=payload.conversation_id,
        channel=Channel(payload.channel.value),
        use_tools=payload.use_tools,
        use_rag=payload.use_rag,
        metadata=payload.metadata,
    )
    return ORJSONResponse(
        ChatResponse(
            conversation_id=result.conversation_id,
            message_id=result.message_id,
            content=result.content,
            finish_reason=result.finish_reason,
            used_tools=result.used_tools,
            citations=result.citations,
        ).model_dump(mode="json")
    )
