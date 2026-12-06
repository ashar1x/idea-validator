"""Authentication routes: /auth/register and /auth/login."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.profile.src.services.auth_service import AuthService


class AuthCredentials(BaseModel):
    email: str
    password: str


def build_auth_router(auth_service: AuthService) -> APIRouter:
    router = APIRouter(prefix="/auth", tags=["auth"])

    @router.post("/register")
    def register(payload: AuthCredentials) -> dict[str, str]:
        try:
            return auth_service.register(payload.email, payload.password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/login")
    def login(payload: AuthCredentials) -> dict[str, str]:
        try:
            return auth_service.login(payload.email, payload.password)
        except PermissionError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    return router
