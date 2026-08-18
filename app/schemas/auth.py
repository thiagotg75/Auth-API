from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    totp_code: str | None = None  # obrigatório se o usuário tiver 2FA ativo


class LoginResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    two_factor_required: bool = False


class Enable2FAResponse(BaseModel):
    secret: str
    otpauth_url: str
    qr_code_base64: str


class Verify2FARequest(BaseModel):
    totp_code: str


class LogoutRequest(BaseModel):
    refresh_token: str
