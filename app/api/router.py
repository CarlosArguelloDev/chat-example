from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import auth, chat, health, rag, ws

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(rag.router)
api_router.include_router(ws.router)
