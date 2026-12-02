import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import jwt
from dotenv import load_dotenv

load_dotenv()
ALGORITMO_JWT = "HS256"

def criar_token(usuarios: str) -> str:
    expiracao = datetime.now(timezone.utc) + timedelta(minutes=30)
    dados = {"sub": usuarios, "exp": expiracao}
    return jwt.encode(dados, os.environ["JWT_SECRET"], algorithm=ALGORITMO_JWT)

def ler_usuario_do_token(token: str) -> str:
    dados = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[ALGORITMO_JWT], options={"require": ["sub", "exp"]})
    return dados["sub"]

bearer = HTTPBearer(auto_error=False)


def exigir_usuario(
    credenciais: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer)
    ],
) -> str:
    erro = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token ausente, inválido ou expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credenciais is None:
        raise erro

    try:
        usuario = ler_usuario_do_token(credenciais.credentials)
    except jwt.InvalidTokenError as exc:
        raise erro from exc

    if usuario != os.environ["AUTH_USUARIO"]:
        raise erro

    return usuario