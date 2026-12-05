"""Authentication service using PBKDF2 password hashing and HMAC tokens."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import uuid

from services.profile.src.repositories.profile_repo import ProfileRepository


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt, expected = stored.split("$", 1)
    actual = _hash_password(password, salt=salt).split("$", 1)[1]
    return hmac.compare_digest(actual, expected)


class AuthService:
    def __init__(self, repo: ProfileRepository, secret: str | None = None) -> None:
        self.repo = repo
        raw_secret = secret if secret is not None else (os.getenv("SESSION_SECRET") or "dev-session-secret")
        self._secret = raw_secret.encode("utf-8")

    def _issue_token(self, user_id: str) -> str:
        sig = hmac.new(self._secret, user_id.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return f"{user_id}.{sig}"

    def register(self, email: str, password: str) -> dict[str, str]:
        normalized = email.strip().lower()
        if not normalized or "@" not in normalized:
            raise ValueError("valid email is required")
        if len(password) < 6:
            raise ValueError("password must be at least 6 characters")
        if self.repo.get_user_by_email(normalized) is not None:
            raise ValueError("email already registered")
        user_id = f"u_{uuid.uuid4().hex[:10]}"
        self.repo.create_user(user_id=user_id, email=normalized, password_hash=_hash_password(password))
        return {"user_id": user_id, "email": normalized, "token": self._issue_token(user_id)}

    def login(self, email: str, password: str) -> dict[str, str]:
        normalized = email.strip().lower()
        row = self.repo.get_user_by_email(normalized)
        if row is None or not _verify_password(password, row.password_hash):
            raise PermissionError("invalid email or password")
        return {"user_id": row.id, "email": row.email, "token": self._issue_token(row.id)}
