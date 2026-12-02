from fastapi import APIRouter, HTTPException, Query, Response, status, Depends
from typing import Annotated
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select
from database import engine
from models.produto import Produto
from schemas.produto import ProdutoCriar, ProdutoResposta
from seguranca import exigir_usuario
from cache import (invalidar_produto_cache, ler_produto_cache, salvar_produto_cache,)
from fila import enfileirar_alerta_estoque

router = APIRouter(prefix="/produtos", tags=["Produtos"], dependencies=[Depends(exigir_usuario)])

@router.post("", status_code=status.HTTP_201_CREATED)
def criar_produto(dados: ProdutoCriar) -> ProdutoResposta:
    with Session(engine) as sessao:
        produto = Produto(**dados.model_dump())
        sessao.add(produto)
        sessao.commit()
        sessao.refresh(produto)
        resposta = ProdutoResposta.model_validate(produto)

    enfileirar_alerta_estoque(resposta.id, resposta.quantidade_em_estoque)
    return resposta

@router.get("/{produto_id}")
def obter_produto(produto_id: int) -> ProdutoResposta:
    produto_em_cache = ler_produto_cache(produto_id)
    if produto_em_cache is not None:
        return produto_em_cache

    consulta = (
        select(Produto)
        .where(Produto.id == produto_id)
        .with_for_update(read=True)
    )

    with Session(engine) as sessao:
        produto = sessao.scalars(consulta).one_or_none()
        if produto is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Produto não encontrado",
            )

        resposta = ProdutoResposta.model_validate(produto)
        salvar_produto_cache(resposta)
        return resposta

@router.put("/{produto_id}")
def atualizar_produto(produto_id: int, dados: ProdutoCriar) -> ProdutoResposta:
    with Session(engine) as sessao:
        produto = sessao.get(Produto, produto_id)
        if produto is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produto não encontrado")
        produto.nome = dados.nome
        produto.preco = dados.preco
        produto.quantidade_em_estoque = dados.quantidade_em_estoque

        sessao.commit()
        sessao.refresh(produto)
        invalidar_produto_cache(produto_id)
        resposta = ProdutoResposta.model_validate(produto)

    enfileirar_alerta_estoque(resposta.id, resposta.quantidade_em_estoque)
    return resposta

@router.delete("/{produto_id}", status_code=status.HTTP_204_NO_CONTENT)
def deletar_produto(produto_id: int) -> Response:
    with Session(engine) as sessao:
        produto = sessao.get(Produto, produto_id)
        if produto is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produto não encontrado")
        
        sessao.delete(produto)
        sessao.commit()
        invalidar_produto_cache(produto_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.get("")
def listar_produtos(
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamanho: Annotated[int, Query(ge=1, le=100)] = 20,
    nome: Annotated[str | None, Query(min_length=1)] = None,
    preco_minimo: Annotated[Decimal | None, Query(ge=0)] = None,
    preco_maximo: Annotated[Decimal | None, Query(ge=0)] = None,
    estoque_abaixo_de: Annotated[int | None, Query(ge=0)] = None,
) -> list[ProdutoResposta]:
    if (
        preco_minimo is not None
        and preco_maximo is not None
        and preco_minimo > preco_maximo
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O preço mínimo deve ser menor ou igual ao máximo.",
        )

    consulta = select(Produto)

    if nome and nome.strip():
        consulta = consulta.where(
            Produto.nome.icontains(nome.strip(), autoescape=True)
        )

    if preco_minimo is not None:
        consulta = consulta.where(Produto.preco >= preco_minimo)

    if preco_maximo is not None:
        consulta = consulta.where(Produto.preco <= preco_maximo)

    if estoque_abaixo_de is not None:
        consulta = consulta.where(
            Produto.quantidade_em_estoque < estoque_abaixo_de
        )

    consulta = (
        consulta.order_by(Produto.id)
        .offset((pagina - 1) * tamanho)
        .limit(tamanho)
    )

    with Session(engine) as sessao:
        produtos = sessao.scalars(consulta).all()
        return [ProdutoResposta.model_validate(produto) for produto in produtos]