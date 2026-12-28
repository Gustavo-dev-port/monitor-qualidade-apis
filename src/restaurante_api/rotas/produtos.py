import sqlite3
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from ..banco import Conexao, transacao
from ..modelos import Erro, Id, Produto, ProdutoNovo

router = APIRouter(prefix="/produtos", tags=["produtos"])


def _para_produto(linha: sqlite3.Row) -> Produto:
    return Produto(
        id=linha["id"],
        nome=linha["nome"],
        categoria=linha["categoria"],
        preco=linha["preco_centavos"] / 100,
    )


@router.get("", summary="Lista os produtos")
def listar(conexao: Conexao) -> list[Produto]:
    return [_para_produto(linha) for linha in conexao.execute("SELECT * FROM produtos ORDER BY id")]


@router.get("/{produto_id}", summary="Busca um produto", responses={404: {"model": Erro}})
def buscar(produto_id: Annotated[Id, Path()], conexao: Conexao) -> Produto:
    linha = conexao.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
    if linha is None:
        raise HTTPException(404, "Produto não encontrado")
    return _para_produto(linha)


@router.post("", summary="Cadastra um produto", status_code=201, responses={409: {"model": Erro}})
def cadastrar(novo: ProdutoNovo, conexao: Conexao) -> Produto:
    centavos = round(novo.preco * 100)
    try:
        with transacao(conexao):
            cursor = conexao.execute(
                "INSERT INTO produtos (nome, categoria, preco_centavos) VALUES (?, ?, ?)",
                (novo.nome, novo.categoria, centavos),
            )
            conexao.execute(
                "INSERT INTO estoque (produto_id, quantidade) VALUES (?, ?)",
                (cursor.lastrowid, novo.quantidade_inicial),
            )
    except sqlite3.IntegrityError as erro:
        raise HTTPException(409, "Já existe um produto com esse nome") from erro
    return Produto(
        id=cursor.lastrowid, nome=novo.nome, categoria=novo.categoria, preco=centavos / 100
    )
