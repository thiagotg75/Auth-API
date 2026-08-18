from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    Enable2FAResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    Verify2FARequest,
)
from app.schemas.token import RefreshRequest, Token
from app.schemas.user import UserCreate, UserRead
from app.services import auth_service, twofa_service

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if auth_service.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=400, detail="E-mail já cadastrado")

    user = auth_service.create_user(
        db, email=payload.email, password=payload.password, full_name=payload.full_name
    )
    return user


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos")

    if user.is_2fa_enabled:
        if not payload.totp_code:
            return LoginResponse(two_factor_required=True)
        if not twofa_service.verify_totp_code(user.totp_secret, payload.totp_code):
            raise HTTPException(status_code=401, detail="Código 2FA inválido")

    access_token, refresh_token = auth_service.issue_tokens(
        db,
        user,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    return LoginResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=Token)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    result = auth_service.rotate_refresh_token(db, payload.refresh_token)
    if result is None:
        raise HTTPException(status_code=401, detail="Refresh token inválido ou expirado")

    access_token, refresh_token = result
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest, db: Session = Depends(get_db)):
    auth_service.revoke_refresh_token(db, payload.refresh_token)
    return None


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/2fa/enable", response_model=Enable2FAResponse)
def enable_2fa(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if current_user.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA já está ativado")

    secret = twofa_service.generate_totp_secret()
    otpauth_url = twofa_service.get_provisioning_uri(secret, current_user.email)
    qr_code = twofa_service.generate_qr_code_base64(otpauth_url)

    # secret fica "pendente" até a confirmação em /2fa/verify
    current_user.totp_secret = secret
    db.commit()

    return Enable2FAResponse(secret=secret, otpauth_url=otpauth_url, qr_code_base64=qr_code)


@router.post("/2fa/verify", status_code=status.HTTP_200_OK)
def verify_2fa(
    payload: Verify2FARequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="2FA não foi iniciado para este usuário")

    if not twofa_service.verify_totp_code(current_user.totp_secret, payload.totp_code):
        raise HTTPException(status_code=401, detail="Código 2FA inválido")

    current_user.is_2fa_enabled = True
    db.commit()
    return {"detail": "2FA ativado com sucesso"}


@router.post("/2fa/disable", status_code=status.HTTP_200_OK)
def disable_2fa(
    payload: Verify2FARequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA não está ativado")

    if not twofa_service.verify_totp_code(current_user.totp_secret, payload.totp_code):
        raise HTTPException(status_code=401, detail="Código 2FA inválido")

    current_user.is_2fa_enabled = False
    current_user.totp_secret = None
    db.commit()
    return {"detail": "2FA desativado com sucesso"}
