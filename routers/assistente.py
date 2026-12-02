from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from assistente_estoque import interpretar_pergunta
from database import engine
from models.produto import Produto, filtro_estoque_abaixo
from schemas.produto import ProdutoResposta
from seguranca import exigir_usuario

router = APIRouter(
    prefix="/assistente",
    tags=["Assistente"],
    dependencies=[Depends(exigir_usuario)],
)

MAX_PRODUTOS = 100


class PerguntaEstoque(BaseModel):
    pergunta: str = Field(min_length=1, max_length=300)


class RespostaEstoque(BaseModel):
    acao: Literal["consultar_estoque"]
    limite: int
    produtos: list[ProdutoResposta]
    tem_mais: bool


@router.post("/perguntas")
def responder_pergunta(dados: PerguntaEstoque) -> RespostaEstoque:
    try:
        acao = interpretar_pergunta(dados.pergunta)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    consulta = (
        select(Produto)
        .where(filtro_estoque_abaixo(acao.limite))
        .order_by(Produto.id)
        .limit(MAX_PRODUTOS + 1)
    )

    with Session(engine) as sessao:
        produtos = sessao.scalars(consulta).all()
        return RespostaEstoque(
            acao=acao.acao,
            limite=acao.limite,
            produtos=[
                ProdutoResposta.model_validate(produto)
                for produto in produtos[:MAX_PRODUTOS]
            ],
            tem_mais=len(produtos) > MAX_PRODUTOS,
        )