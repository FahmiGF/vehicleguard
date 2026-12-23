"""Authentication routes."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginRequest, TokenResponse, UserOut
from ..security import create_access_token, verify_password
from ..services.audit import write_audit
from ..services.serializers import user_to_dict

router = APIRouter(prefix="/api/auth", tags=["auth"])

_attempts: dict[str, list[float]] = {}


def _rate_limited(key: str) -> bool:
    now = time.time()
    window = settings.login_rate_window_seconds
    attempts = [stamp for stamp in _attempts.get(key, []) if now - stamp < window]
    _attempts[key] = attempts
    return len(attempts) >= settings.login_rate_limit


def _record_attempt(key: str) -> None:
    _attempts.setdefault(key, []).append(time.time())


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client = request.client.host if request.client else "unknown"
    key = f"{client}:{payload.email.lower()}"
    if _rate_limited(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Terlalu banyak percobaan login. Coba lagi beberapa menit.",
        )

    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        _record_attempt(key)
        write_audit(db, None, "auth.login_failed", "user", detail=payload.email, ip_address=client)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email atau password salah")

    _attempts.pop(key, None)
    token = create_access_token(user.id, user.role)
    write_audit(db, user, "auth.login", "user", user.id, ip_address=client)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": settings.jwt_ttl_minutes,
        "user": user_to_dict(user),
    }


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_to_dict(user)
