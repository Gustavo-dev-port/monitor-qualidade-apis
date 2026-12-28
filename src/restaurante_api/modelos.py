"""Formatos de entrada e saída da API. O FastAPI gera o OpenAPI a partir deles."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
# Limite do inteiro do SQLite; acima disso o banco recusaria o valor.
Id = Annotated[int, Field(ge=1, le=2**63 - 1)]
Categoria = Literal["entrada", "prato", "bebida", "sobremesa"]


class ProdutoNovo(BaseModel):
    nome: Texto
    categoria: Categoria
    preco: float = Field(ge=0.01, le=10_000, multiple_of=0.01, examples=[29.9])
    quantidade_inicial: int = Field(default=0, ge=0, le=100_000)


class Produto(BaseModel):
    id: int
    nome: str
    categoria: Categoria
    preco: float


class Estoque(BaseModel):
    produto_id: int
    nome: str
    quantidade: int


class EstoqueNovo(BaseModel):
    quantidade: int = Field(ge=0, le=100_000)


class ItemNovo(BaseModel):
    produto_id: Id
    quantidade: int = Field(gt=0, le=1_000)


class PedidoNovo(BaseModel):
    itens: list[ItemNovo] = Field(min_length=1, max_length=50)


class ItemPedido(BaseModel):
    produto_id: int
    nome: str
    quantidade: int
    preco_unitario: float
    subtotal: float


class Pedido(BaseModel):
    id: int
    status: Literal["aberto", "cancelado"]
    criado_em: datetime
    itens: list[ItemPedido]
    total: float


class Erro(BaseModel):
    detail: str
