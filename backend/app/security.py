"""Stdlib PBKDF2 password hashing (no native bcrypt dependency) + PyJWT bearer tokens."""
import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from .models import Role, User

bearer = HTTPBearer(auto_error=True)


def hash_password(raw: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", raw.encode(), bytes.fromhex(salt), 260_000)
    return f"pbkdf2_sha256$260000${salt}${base64.b64encode(dk).decode()}"


def verify_password(raw: str, stored: str) -> bool:
    try:
        _, iters, salt, expected = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", raw.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(base64.b64encode(dk).decode(), expected)
    except Exception:
        return False


# Verified against when the account doesn't exist, so login timing doesn't reveal valid emails.
DUMMY_HASH = hash_password("not-a-real-password-value")


def create_token(user: User) -> str:
    payload = {
        "sub": str(user.id), "email": user.email, "role": user.role.value,
        "exp": datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_refresh_token(db, user: User):
    """Returns (raw_token, row). Only the hash is persisted — DB is the session store."""
    from .models import RefreshToken
    raw = secrets.token_urlsafe(48)
    row = RefreshToken(user_id=user.id, token_hash=hash_token(raw),
                       expires_at=datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))
    db.add(row)
    db.flush()
    return raw, row


def get_current_user(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> User:
    try:
        payload = jwt.decode(creds.credentials, settings.SECRET_KEY, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found / inactive")
    return user


def require_manager(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Manager role required")
    return user
