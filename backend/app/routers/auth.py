"""
Auth: short-lived JWT access token (body) + rotating refresh token (httpOnly cookie,
hashed in `refresh_tokens`). Login rate-limiting is DB-backed (`login_attempts`) so it
works identically across multiple backend instances sharing one MySQL.
"""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session
from ..config import settings
from ..database import get_db
from ..models import LoginAttempt, RefreshToken, User
from ..schemas import LoginIn, TokenOut, UserOut
from ..security import DUMMY_HASH, create_refresh_token, create_token, get_current_user, hash_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_LOGIN_PER_MINUTE = 10
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(resp: Response, raw: str):
    resp.set_cookie(settings.REFRESH_COOKIE_NAME, raw, max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
                    path=COOKIE_PATH, httponly=True, samesite="lax", secure=settings.is_production)


def _clear_refresh_cookie(resp: Response):
    resp.delete_cookie(settings.REFRESH_COOKIE_NAME, path=COOKIE_PATH, httponly=True, samesite="lax")


def _db_rate_limited(db: Session, ip: str) -> bool:
    cutoff = datetime.utcnow() - timedelta(minutes=1)
    count = db.query(LoginAttempt).filter(LoginAttempt.ip == ip, LoginAttempt.created_at >= cutoff).count()
    if count >= MAX_LOGIN_PER_MINUTE:
        return True
    db.add(LoginAttempt(ip=ip))
    db.query(LoginAttempt).filter(LoginAttempt.created_at < datetime.utcnow() - timedelta(hours=1)).delete()
    db.commit()
    return False


@router.post("/login", response_model=TokenOut)
def login(request: Request, body: LoginIn, resp: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    if _db_rate_limited(db, ip):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many login attempts, try again in a minute")
    user = db.query(User).filter(User.email == body.email.lower()).first()
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)  # timing-safe
    if not user or not password_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "User is inactive")
    raw_refresh, _row = create_refresh_token(db, user)
    db.commit()
    _set_refresh_cookie(resp, raw_refresh)
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenOut)
def refresh(request: Request, resp: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No refresh token")
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(raw)).first()
    if not row:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token")
    if row.revoked_at is not None:
        # A rotated token was presented again => treat as theft, revoke the whole family.
        if row.replaced_by_id is not None:
            db.query(RefreshToken).filter(RefreshToken.user_id == row.user_id,
                                          RefreshToken.revoked_at.is_(None)).update({"revoked_at": datetime.utcnow()})
            db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token revoked")
    if row.expires_at < datetime.utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token expired")
    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found / inactive")
    new_raw, new_row = create_refresh_token(db, user)
    row.revoked_at = datetime.utcnow()
    row.replaced_by_id = new_row.id
    db.commit()
    _set_refresh_cookie(resp, new_raw)
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, resp: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if raw:
        db.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(raw),
                                      RefreshToken.revoked_at.is_(None)).update({"revoked_at": datetime.utcnow()})
        db.commit()
    _clear_refresh_cookie(resp)
    resp.status_code = status.HTTP_204_NO_CONTENT
    return resp


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
