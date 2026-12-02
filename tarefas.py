import logging

from sqlalchemy.orm import Session

from database import engine
from models.produto import Produto

logger = logging.getLogger(__name__)
LIMITE_ESTOQUE_BAIXO = 10


def verificar_estoque_baixo(produto_id: int) -> None:
    with Session(engine) as sessao:
        produto = sessao.get(Produto, produto_id)

        if produto is not None and produto.quantidade_em_estoque < LIMITE_ESTOQUE_BAIXO:
            logger.warning(
                "Estoque baixo: produto %s (%s), %s unidades.",
                produto.id,
                produto.nome,
                produto.quantidade_em_estoque,
            )