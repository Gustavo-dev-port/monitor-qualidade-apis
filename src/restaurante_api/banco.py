"""Acesso ao SQLite: esquema, dados fictícios e transações.

Os preços são guardados em centavos (inteiros) para evitar erros de
arredondamento ao somar valores.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

ESQUEMA = """
CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE,
    categoria TEXT NOT NULL,
    preco_centavos INTEGER NOT NULL CHECK (preco_centavos > 0)
);
CREATE TABLE IF NOT EXISTS estoque (
    produto_id INTEGER PRIMARY KEY REFERENCES produtos (id),
    quantidade INTEGER NOT NULL CHECK (quantidade >= 0)
);
CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('aberto', 'cancelado')),
    criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS itens_pedido (
    pedido_id INTEGER NOT NULL REFERENCES pedidos (id),
    produto_id INTEGER NOT NULL REFERENCES produtos (id),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_centavos INTEGER NOT NULL,
    PRIMARY KEY (pedido_id, produto_id)
);
"""

# (nome, categoria, preço em centavos, quantidade em estoque)
PRODUTOS_INICIAIS = [
    ("Feijoada", "prato", 4290, 20),
    ("Moqueca de peixe", "prato", 5890, 12),
    ("Salada da casa", "entrada", 2350, 30),
    ("Suco de laranja", "bebida", 1190, 50),
    ("Pudim de leite", "sobremesa", 1475, 15),
]

# Um pedido já existente, para o monitor ter um total para conferir.
# (produto_id, quantidade); o estoque acima já desconta esses itens.
ITENS_DO_PEDIDO_INICIAL = [(1, 2), (4, 3)]


def conectar(caminho: Path) -> sqlite3.Connection:
    # O FastAPI pode abrir e usar a conexão em threads diferentes, mas ela
    # pertence a uma única requisição, então não há uso simultâneo.
    conexao = sqlite3.connect(caminho, isolation_level=None, check_same_thread=False)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


@contextmanager
def transacao(conexao: sqlite3.Connection) -> Iterator[None]:
    """Grava tudo ou nada: qualquer exceção desfaz as alterações do bloco."""
    conexao.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conexao.execute("ROLLBACK")
        raise
    conexao.execute("COMMIT")


def inicializar(caminho: Path) -> None:
    """Cria as tabelas e, se o banco estiver vazio, insere os dados fictícios."""
    with closing(conectar(caminho)) as conexao:
        conexao.executescript(ESQUEMA)
        with transacao(conexao):
            if conexao.execute("SELECT EXISTS (SELECT 1 FROM produtos)").fetchone()[0]:
                return
            for nome, categoria, preco, quantidade in PRODUTOS_INICIAIS:
                cursor = conexao.execute(
                    "INSERT INTO produtos (nome, categoria, preco_centavos) VALUES (?, ?, ?)",
                    (nome, categoria, preco),
                )
                conexao.execute(
                    "INSERT INTO estoque (produto_id, quantidade) VALUES (?, ?)",
                    (cursor.lastrowid, quantidade),
                )
            pedido_id = conexao.execute(
                "INSERT INTO pedidos (status, criado_em) VALUES ('aberto', ?)",
                (datetime.now(UTC).isoformat(),),
            ).lastrowid
            for produto_id, quantidade in ITENS_DO_PEDIDO_INICIAL:
                conexao.execute(
                    """
                    INSERT INTO itens_pedido
                    SELECT ?, id, ?, preco_centavos FROM produtos WHERE id = ?
                    """,
                    (pedido_id, quantidade, produto_id),
                )


def obter_conexao(request: Request) -> Iterator[sqlite3.Connection]:
    with closing(conectar(request.app.state.config.caminho_banco)) as conexao:
        yield conexao


Conexao = Annotated[sqlite3.Connection, Depends(obter_conexao)]
