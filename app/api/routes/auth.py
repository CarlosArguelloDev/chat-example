from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
async def register(payload: RegisterRequest, session: SessionDep) -> UserRead:
    user = await AuthService(session).register(email=payload.email, password=payload.password)
    return UserRead(id=user.id, email=user.email, is_active=user.is_active)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: SessionDep) -> TokenResponse:
    token = await AuthService(session).login(email=payload.email, password=payload.password)
    return TokenResponse(access_token=token)
