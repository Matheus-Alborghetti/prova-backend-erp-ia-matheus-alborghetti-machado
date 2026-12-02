from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, field_validator


class ProdutoCriar(BaseModel):
    nome: str
    preco: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    quantidade_em_estoque: int = Field(ge=0)

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, nome: str) -> str:
        nome = nome.strip()

        if not nome or nome.isnumeric():
            raise ValueError("Informe um nome que não seja vazio nem apenas números.")

        return nome

class ProdutoResposta(ProdutoCriar):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_criacao: datetime
    data_atualizacao: datetime