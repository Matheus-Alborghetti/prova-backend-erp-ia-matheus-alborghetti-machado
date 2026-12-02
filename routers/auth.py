import os

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from pwdlib import PasswordHash

from seguranca import criar_token

router = APIRouter(prefix="/auth", tags=["Autenticação"])
senhas = PasswordHash.recommended()

class DadosLogin(BaseModel):
    usuario: str
    senha: str

class TokenResposta(BaseModel):
    access_token: str
    token_type: str

@router.post("/login")
def login(dados: DadosLogin) -> TokenResposta:
    senha_valida = senhas.verify(dados.senha, os.environ["AUTH_SENHA_HASH"])

    if dados.usuario != os.environ["AUTH_USUARIO"] or not senha_valida:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário ou senha inválidos")
    
    return TokenResposta(access_token=criar_token(dados.usuario), token_type="bearer")