"""Banco SQLite do monitor: cadastro das APIs e histórico das execuções."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS apis (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE,
    url_base TEXT NOT NULL,
    limite_espera_s REAL NOT NULL,
    intervalo_s INTEGER NOT NULL,
    ultimo_agendamento REAL
);
CREATE TABLE IF NOT EXISTS verificacoes (
    id INTEGER PRIMARY KEY,
    api_id INTEGER NOT NULL REFERENCES apis (id),
    nome TEXT NOT NULL,
    ativa INTEGER NOT NULL DEFAULT 1,
    definicao TEXT NOT NULL,
    UNIQUE (api_id, nome)
);
CREATE TABLE IF NOT EXISTS execucoes (
    id INTEGER PRIMARY KEY,
    api TEXT NOT NULL,
    iniciada_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resultados (
    id INTEGER PRIMARY KEY,
    execucao_id INTEGER NOT NULL REFERENCES execucoes (id),
    nome TEXT NOT NULL,
    metodo TEXT NOT NULL,
    url TEXT NOT NULL,
    status_http INTEGER,
    tempo_ms REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS falhas (
    id INTEGER PRIMARY KEY,
    resultado_id INTEGER NOT NULL REFERENCES resultados (id),
    tipo TEXT NOT NULL,
    mensagem TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS resultados_por_execucao ON resultados (execucao_id);
CREATE INDEX IF NOT EXISTS execucoes_por_api ON execucoes (api, iniciada_em);
CREATE INDEX IF NOT EXISTS falhas_por_resultado ON falhas (resultado_id);
"""


@contextmanager
def abrir(caminho: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        conexao.executescript(ESQUEMA)
        with conexao:  # confirma no fim do bloco ou desfaz se houver erro
            yield conexao
