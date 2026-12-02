import re
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ConsultaEstoque:
    limite: int
    acao: Literal["consultar_estoque"] = "consultar_estoque"


PADRAO_ESTOQUE = re.compile(
    r"(?:quais produtos (?:estão|estao) com|liste (?:os )?produtos com) "
    r"estoque (?:abaixo de|menor que) (?P<limite>[0-9]{1,10})"
    r"(?: unidades?)?\s*\??"
)


def interpretar_pergunta(pergunta: str) -> ConsultaEstoque:
    texto = " ".join(pergunta.casefold().split())
    resultado = PADRAO_ESTOQUE.fullmatch(texto)

    if resultado is None:
        raise ValueError("Tente: quais produtos estão com estoque abaixo de 10 unidades?")

    limite = int(resultado.group("limite"))
    if limite > 2_147_483_647:
        raise ValueError("O limite de estoque excede o valor aceito pelo banco.")

    return ConsultaEstoque(limite=limite)