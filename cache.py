import os

import logging

from pydantic import ValidationError
from redis.exceptions import RedisError
from schemas.produto import ProdutoResposta

from dotenv import load_dotenv
from redis import Redis

load_dotenv()

cliente_redis = Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2
    )

logger = logging.getLogger(__name__)
TTL_PRODUTO = 60


def chave_produto(produto_id: int) -> str:
    return f"produtos:v1:{produto_id}"


def ler_produto_cache(produto_id: int) -> ProdutoResposta | None:
    try:
        dados = cliente_redis.get(chave_produto(produto_id))
        if dados is not None:
            return ProdutoResposta.model_validate_json(dados)
    except (RedisError, ValidationError):
        logger.warning("Falha ao ler o cache do produto %s", produto_id)

    return None


def salvar_produto_cache(produto: ProdutoResposta) -> None:
    try:
        cliente_redis.set(
            chave_produto(produto.id),
            produto.model_dump_json(),
            ex=TTL_PRODUTO,
        )
    except RedisError:
        logger.warning("Falha ao salvar o cache do produto %s", produto.id)


def invalidar_produto_cache(produto_id: int) -> None:
    try:
        cliente_redis.delete(chave_produto(produto_id))
    except RedisError:
        logger.warning("Falha ao invalidar o cache do produto %s", produto_id)