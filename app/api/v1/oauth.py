import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import OAuthAccount, User
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/oauth", tags=["OAuth2"])

# Em produção, troque por um armazenamento persistente (Redis) associado à sessão
_state_store: set[str] = set()


def _get_or_create_oauth_user(
    db: Session, provider: str, provider_user_id: str, email: str, full_name: str | None
) -> User:
    account = (
        db.query(OAuthAccount)
        .filter(
            OAuthAccount.provider == provider,
            OAuthAccount.provider_user_id == str(provider_user_id),
        )
        .first()
    )
    if account:
        return account.user

    user = auth_service.get_user_by_email(db, email)
    if not user:
        user = User(email=email, full_name=full_name, is_verified=True)
        db.add(user)
        db.flush()

    new_account = OAuthAccount(
        user_id=user.id, provider=provider, provider_user_id=str(provider_user_id)
    )
    db.add(new_account)
    db.commit()
    db.refresh(user)
    return user


@router.get("/google/login")
def google_login():
    state = secrets.token_urlsafe(16)
    _state_store.add(state)
    return RedirectResponse(oauth_service.build_google_authorize_url(state))


@router.get("/google/callback")
async def google_callback(
    code: str, state: str = Query(...), db: Session = Depends(get_db)
):
    if state not in _state_store:
        raise HTTPException(status_code=400, detail="State inválido")
    _state_store.discard(state)

    profile = await oauth_service.exchange_google_code(code)
    if not profile.get("email"):
        raise HTTPException(status_code=400, detail="Não foi possível obter o e-mail do Google")

    user = _get_or_create_oauth_user(
        db, "google", profile["sub"], profile["email"], profile.get("name")
    )
    access_token, refresh_token = auth_service.issue_tokens(db, user)

    redirect_url = (
        f"{settings.FRONTEND_URL}/oauth/callback"
        f"?access_token={access_token}&refresh_token={refresh_token}"
    )
    return RedirectResponse(redirect_url)


@router.get("/github/login")
def github_login():
    state = secrets.token_urlsafe(16)
    _state_store.add(state)
    return RedirectResponse(oauth_service.build_github_authorize_url(state))


@router.get("/github/callback")
async def github_callback(
    code: str, state: str = Query(...), db: Session = Depends(get_db)
):
    if state not in _state_store:
        raise HTTPException(status_code=400, detail="State inválido")
    _state_store.discard(state)

    profile = await oauth_service.exchange_github_code(code)
    if not profile.get("email"):
        raise HTTPException(status_code=400, detail="Não foi possível obter o e-mail do GitHub")

    user = _get_or_create_oauth_user(
        db, "github", profile["id"], profile["email"], profile.get("name") or profile.get("login")
    )
    access_token, refresh_token = auth_service.issue_tokens(db, user)

    redirect_url = (
        f"{settings.FRONTEND_URL}/oauth/callback"
        f"?access_token={access_token}&refresh_token={refresh_token}"
    )
    return RedirectResponse(redirect_url)
