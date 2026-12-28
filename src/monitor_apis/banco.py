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
    falhas_para_alertar INTEGER NOT NULL DEFAULT 3,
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
CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY,
    verificacao_id INTEGER NOT NULL REFERENCES verificacoes (id),
    mensagem TEXT NOT NULL,
    aberto_em TEXT NOT NULL,
    encerrado_em TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS um_alerta_aberto
    ON alertas (verificacao_id) WHERE encerrado_em IS NULL;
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


def _atualizar_banco_antigo(conexao: sqlite3.Connection) -> None:
    """Inclui a coluna que os bancos criados na etapa 3 ainda não têm."""

    def falta_a_coluna() -> bool:
        colunas = conexao.execute("SELECT name FROM pragma_table_info('apis')")
        return "falhas_para_alertar" not in {coluna["name"] for coluna in colunas}

    if falta_a_coluna():
        with conexao:
            conexao.execute("BEGIN IMMEDIATE")
            # Outro processo pode ter incluído a coluna enquanto este esperava.
            if falta_a_coluna():
                conexao.execute(
                    "ALTER TABLE apis ADD COLUMN falhas_para_alertar INTEGER NOT NULL DEFAULT 3"
                )


@contextmanager
def abrir(caminho: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        conexao.executescript(ESQUEMA)
        _atualizar_banco_antigo(conexao)
        with conexao:  # confirma no fim do bloco ou desfaz se houver erro
            yield conexao
