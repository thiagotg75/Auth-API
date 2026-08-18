# Auth API

Sistema completo de autenticação construído com **FastAPI**, **SQLAlchemy** e **PostgreSQL**.

## Funcionalidades

- Registro e login com e-mail/senha (hash bcrypt)
- **JWT** com access token + **refresh token** (rotação automática a cada uso)
- **OAuth2** social login com **Google** e **GitHub**
- **2FA** (TOTP) compatível com Google Authenticator / Authy, com QR Code
- Logout com revogação de refresh token
- Documentação **Swagger/OpenAPI** automática (`/docs` e `/redoc`)
- Pronto para rodar com Docker Compose (API + PostgreSQL)

## Stack

| Camada | Tecnologia |
|---|---|
| Framework | FastAPI |
| ORM | SQLAlchemy 2.x |
| Banco de dados | PostgreSQL |
| Autenticação | JWT (python-jose) + Passlib (bcrypt) |
| OAuth2 | httpx (integração direta com Google/GitHub) |
| 2FA | pyotp + qrcode |

## Estrutura do projeto

```
auth-api/
├── app/
│   ├── main.py                 # instância FastAPI, rotas e CORS
│   ├── config.py                # variáveis de ambiente (Pydantic Settings)
│   ├── database.py              # engine, sessão e Base do SQLAlchemy
│   ├── models/
│   │   └── user.py              # User, RefreshToken, OAuthAccount
│   ├── schemas/                 # Pydantic (request/response)
│   ├── core/
│   │   ├── security.py          # hash de senha e criação/validação de JWT
│   │   └── deps.py              # dependências (get_current_user, etc.)
│   ├── services/
│   │   ├── auth_service.py      # regras de negócio de autenticação
│   │   ├── twofa_service.py     # geração/validação de TOTP e QR Code
│   │   └── oauth_service.py     # fluxo OAuth2 Google/GitHub
│   └── api/v1/
│       ├── auth.py              # /auth/*
│       ├── oauth.py             # /oauth/*
│       └── users.py             # /users/*
├── tests/
│   └── test_auth.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── .gitignore
```

## Como rodar

### 1. Com Docker (recomendado)

```bash
cp .env.example .env
# edite o .env com suas credenciais OAuth2, se for usar login social

docker compose up --build
```

A API sobe em `http://localhost:8000`. Documentação interativa em `http://localhost:8000/docs`.

### 2. Localmente

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# ajuste DATABASE_URL para seu Postgres local

uvicorn app.main:app --reload
```

> As tabelas são criadas automaticamente na inicialização (`Base.metadata.create_all`).
> Para produção, recomenda-se migrar para **Alembic** e versionar o schema.

## Configurando OAuth2

**Google** — crie credenciais OAuth2 no [Google Cloud Console](https://console.cloud.google.com/apis/credentials) e defina o redirect URI como `http://localhost:8000/api/v1/oauth/google/callback`.

**GitHub** — crie um OAuth App em `Settings > Developer settings > OAuth Apps` e defina o callback como `http://localhost:8000/api/v1/oauth/github/callback`.

Preencha `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID` e `GITHUB_CLIENT_SECRET` no `.env`.

## Principais endpoints

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/v1/auth/register` | Cria novo usuário |
| POST | `/api/v1/auth/login` | Login (retorna tokens ou pede código 2FA) |
| POST | `/api/v1/auth/refresh` | Gera novo par de tokens a partir do refresh token |
| POST | `/api/v1/auth/logout` | Revoga um refresh token |
| GET | `/api/v1/auth/me` | Dados do usuário autenticado |
| POST | `/api/v1/auth/2fa/enable` | Inicia ativação do 2FA (retorna QR Code) |
| POST | `/api/v1/auth/2fa/verify` | Confirma o código TOTP e ativa o 2FA |
| POST | `/api/v1/auth/2fa/disable` | Desativa o 2FA |
| GET | `/api/v1/oauth/google/login` | Redireciona para login com Google |
| GET | `/api/v1/oauth/google/callback` | Callback do Google |
| GET | `/api/v1/oauth/github/login` | Redireciona para login com GitHub |
| GET | `/api/v1/oauth/github/callback` | Callback do GitHub |

## Fluxo de autenticação com 2FA

1. `POST /auth/login` com e-mail/senha.
2. Se o usuário tiver 2FA ativo, a resposta retorna `two_factor_required: true` (sem tokens).
3. Reenvie `POST /auth/login` incluindo o campo `totp_code` com o código do app autenticador.
4. Tokens são emitidos normalmente após validação do código.

## Testes

```bash
pytest
```

## Segurança — pontos de atenção antes de ir para produção

- Troque `JWT_SECRET_KEY` por um valor longo e aleatório (nunca versione o `.env` real).
- Restrinja `allow_origins` do CORS ao domínio real do frontend.
- Substitua o armazenamento em memória do `state` do OAuth2 (`_state_store`) por Redis ou sessão persistente.
- Adicione rate limiting nas rotas de login/registro (ex.: `slowapi`).
- Configure HTTPS e cookies `httpOnly`/`Secure` caso opte por armazenar tokens em cookies em vez de retorná-los no corpo da resposta.
- Migre a criação de tabelas para **Alembic** para controle de versões do schema.

## Licença

MIT
