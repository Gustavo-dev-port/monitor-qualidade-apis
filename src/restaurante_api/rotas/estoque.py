import sqlite3
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from ..banco import Conexao
from ..modelos import Erro, Estoque, EstoqueNovo, Id

router = APIRouter(prefix="/estoque", tags=["estoque"])

CONSULTA = """
SELECT e.produto_id, p.nome, e.quantidade
FROM estoque e JOIN produtos p ON p.id = e.produto_id
"""


def _buscar(conexao: sqlite3.Connection, produto_id: int) -> Estoque:
    linha = conexao.execute(CONSULTA + "WHERE e.produto_id = ?", (produto_id,)).fetchone()
    if linha is None:
        raise HTTPException(404, "Produto não encontrado")
    return Estoque(**linha)


@router.get("", summary="Lista o estoque")
def listar(conexao: Conexao) -> list[Estoque]:
    return [Estoque(**linha) for linha in conexao.execute(CONSULTA + "ORDER BY e.produto_id")]


@router.get(
    "/{produto_id}", summary="Consulta o estoque de um produto", responses={404: {"model": Erro}}
)
def buscar(produto_id: Annotated[Id, Path()], conexao: Conexao) -> Estoque:
    return _buscar(conexao, produto_id)


@router.put(
    "/{produto_id}", summary="Define a quantidade em estoque", responses={404: {"model": Erro}}
)
def definir(produto_id: Annotated[Id, Path()], novo: EstoqueNovo, conexao: Conexao) -> Estoque:
    conexao.execute(
        "UPDATE estoque SET quantidade = ? WHERE produto_id = ?", (novo.quantidade, produto_id)
    )
    return _buscar(conexao, produto_id)
