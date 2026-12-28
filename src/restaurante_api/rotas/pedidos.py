import sqlite3
from collections import Counter
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from ..banco import Conexao, transacao
from ..modelos import Erro, Id, ItemPedido, Pedido, PedidoNovo

router = APIRouter(prefix="/pedidos", tags=["pedidos"])


def _montar(conexao: sqlite3.Connection, pedido: sqlite3.Row) -> Pedido:
    linhas = conexao.execute(
        """
        SELECT i.produto_id, p.nome, i.quantidade, i.preco_unitario_centavos
        FROM itens_pedido i JOIN produtos p ON p.id = i.produto_id
        WHERE i.pedido_id = ? ORDER BY i.produto_id
        """,
        (pedido["id"],),
    ).fetchall()
    itens = [
        ItemPedido(
            produto_id=linha["produto_id"],
            nome=linha["nome"],
            quantidade=linha["quantidade"],
            preco_unitario=linha["preco_unitario_centavos"] / 100,
            subtotal=linha["quantidade"] * linha["preco_unitario_centavos"] / 100,
        )
        for linha in linhas
    ]
    total = sum(linha["quantidade"] * linha["preco_unitario_centavos"] for linha in linhas)
    return Pedido(
        id=pedido["id"],
        status=pedido["status"],
        criado_em=pedido["criado_em"],
        itens=itens,
        total=total / 100,
    )


def _buscar(conexao: sqlite3.Connection, pedido_id: int) -> Pedido:
    linha = conexao.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if linha is None:
        raise HTTPException(404, "Pedido não encontrado")
    return _montar(conexao, linha)


@router.get("", summary="Lista os pedidos")
def listar(conexao: Conexao) -> list[Pedido]:
    linhas = conexao.execute("SELECT * FROM pedidos ORDER BY id").fetchall()
    return [_montar(conexao, linha) for linha in linhas]


@router.get("/{pedido_id}", summary="Busca um pedido", responses={404: {"model": Erro}})
def buscar(pedido_id: Annotated[Id, Path()], conexao: Conexao) -> Pedido:
    return _buscar(conexao, pedido_id)


@router.post(
    "",
    summary="Cria um pedido e baixa o estoque",
    status_code=201,
    responses={404: {"model": Erro}, 409: {"model": Erro}},
)
def criar(novo: PedidoNovo, conexao: Conexao) -> Pedido:
    # O mesmo produto pode vir em mais de um item; as quantidades são somadas.
    quantidades = Counter()
    for item in novo.itens:
        quantidades[item.produto_id] += item.quantidade

    with transacao(conexao):
        pedido_id = conexao.execute(
            "INSERT INTO pedidos (status, criado_em) VALUES ('aberto', ?)",
            (datetime.now(UTC).isoformat(),),
        ).lastrowid
        for produto_id, quantidade in quantidades.items():
            produto = conexao.execute(
                """
                SELECT p.nome, p.preco_centavos, e.quantidade
                FROM produtos p JOIN estoque e ON e.produto_id = p.id WHERE p.id = ?
                """,
                (produto_id,),
            ).fetchone()
            if produto is None:
                raise HTTPException(404, f"Produto {produto_id} não encontrado")
            if produto["quantidade"] < quantidade:
                raise HTTPException(409, f"Estoque insuficiente de {produto['nome']}")
            conexao.execute(
                "UPDATE estoque SET quantidade = quantidade - ? WHERE produto_id = ?",
                (quantidade, produto_id),
            )
            conexao.execute(
                "INSERT INTO itens_pedido VALUES (?, ?, ?, ?)",
                (pedido_id, produto_id, quantidade, produto["preco_centavos"]),
            )
    return _buscar(conexao, pedido_id)


@router.post(
    "/{pedido_id}/cancelar",
    summary="Cancela um pedido e devolve o estoque",
    responses={404: {"model": Erro}, 409: {"model": Erro}},
)
def cancelar(pedido_id: Annotated[Id, Path()], conexao: Conexao) -> Pedido:
    with transacao(conexao):
        pedido = _buscar(conexao, pedido_id)
        if pedido.status == "cancelado":
            raise HTTPException(409, "O pedido já foi cancelado")
        conexao.execute("UPDATE pedidos SET status = 'cancelado' WHERE id = ?", (pedido_id,))
        for item in pedido.itens:
            conexao.execute(
                "UPDATE estoque SET quantidade = quantidade + ? WHERE produto_id = ?",
                (item.quantidade, item.produto_id),
            )
    return _buscar(conexao, pedido_id)
