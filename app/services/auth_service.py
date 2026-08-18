from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import RefreshToken, User


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def create_user(db: Session, email: str, password: str, full_name: str | None = None) -> User:
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if not user or not user.hashed_password:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def issue_tokens(db: Session, user: User, user_agent: str | None = None, ip_address: str | None = None):
    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))

    expires_at = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db_refresh = RefreshToken(
        token=refresh_token,
        user_id=user.id,
        expires_at=expires_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.add(db_refresh)
    db.commit()

    return access_token, refresh_token


def rotate_refresh_token(db: Session, refresh_token: str):
    """Valida um refresh token, revoga o antigo e emite um novo par de tokens."""
    payload = decode_token(refresh_token)
    if payload is None or payload.get("type") != "refresh":
        return None

    db_token = (
        db.query(RefreshToken)
        .filter(RefreshToken.token == refresh_token, RefreshToken.revoked.is_(False))
        .first()
    )
    if db_token is None or db_token.expires_at < datetime.utcnow():
        return None

    user = db.query(User).filter(User.id == db_token.user_id).first()
    if user is None or not user.is_active:
        return None

    # revoga o token usado (rotação de refresh token)
    db_token.revoked = True
    db.commit()

    return issue_tokens(db, user)


def revoke_refresh_token(db: Session, refresh_token: str) -> bool:
    db_token = db.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    if db_token is None:
        return False
    db_token.revoked = True
    db.commit()
    return True
