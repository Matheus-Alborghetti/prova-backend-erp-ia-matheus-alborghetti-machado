from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from models import Base

class Produto(Base):
    __tablename__ = "produtos"

    __table_args__ = (
        CheckConstraint("preco >= 0", name="ck_produtos_preco"),
        CheckConstraint("quantidade_em_estoque >= 0", name="ck_produtos_quantidade_estoque"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(Text)
    preco: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    quantidade_em_estoque: Mapped[int]

    data_criacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    data_atualizacao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

def filtro_estoque_abaixo(limite: int):
    return Produto.quantidade_em_estoque < limite