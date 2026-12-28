"""Histórico das execuções em SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .resultados import Execucao, Falha, Resultado, TipoFalha

ESQUEMA = """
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
CREATE INDEX IF NOT EXISTS falhas_por_resultado ON falhas (resultado_id);
"""


@dataclass(frozen=True)
class ResumoExecucao:
    id: int
    api: str
    iniciada_em: datetime
    total: int
    reprovadas: int


@contextmanager
def _abrir(caminho: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(caminho)) as conexao:
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        conexao.executescript(ESQUEMA)
        with conexao:  # confirma no fim do bloco ou desfaz se houver erro
            yield conexao


def salvar(caminho: Path, execucao: Execucao) -> int:
    with _abrir(caminho) as conexao:
        execucao_id = conexao.execute(
            "INSERT INTO execucoes (api, iniciada_em) VALUES (?, ?)",
            (execucao.api, execucao.iniciada_em.isoformat()),
        ).lastrowid
        for r in execucao.resultados:
            resultado_id = conexao.execute(
                """
                INSERT INTO resultados (execucao_id, nome, metodo, url, status_http, tempo_ms)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (execucao_id, r.nome, r.metodo, r.url, r.status_http, r.tempo_ms),
            ).lastrowid
            conexao.executemany(
                "INSERT INTO falhas (resultado_id, tipo, mensagem) VALUES (?, ?, ?)",
                [(resultado_id, falha.tipo.value, falha.mensagem) for falha in r.falhas],
            )
    return execucao_id


def listar(caminho: Path, limite: int = 10) -> list[ResumoExecucao]:
    """Últimas execuções, da mais recente para a mais antiga."""
    with _abrir(caminho) as conexao:
        linhas = conexao.execute(
            """
            SELECT e.id, e.api, e.iniciada_em, COUNT(r.id) AS total,
                   COUNT(CASE WHEN EXISTS (
                       SELECT 1 FROM falhas f WHERE f.resultado_id = r.id
                   ) THEN 1 END) AS reprovadas
            FROM execucoes e LEFT JOIN resultados r ON r.execucao_id = e.id
            GROUP BY e.id ORDER BY e.id DESC LIMIT ?
            """,
            (limite,),
        ).fetchall()
    return [
        ResumoExecucao(
            id=linha["id"],
            api=linha["api"],
            iniciada_em=datetime.fromisoformat(linha["iniciada_em"]),
            total=linha["total"],
            reprovadas=linha["reprovadas"],
        )
        for linha in linhas
    ]


def carregar(caminho: Path, execucao_id: int) -> Execucao | None:
    with _abrir(caminho) as conexao:
        execucao = conexao.execute(
            "SELECT * FROM execucoes WHERE id = ?", (execucao_id,)
        ).fetchone()
        if execucao is None:
            return None
        resultados = []
        for linha in conexao.execute(
            "SELECT * FROM resultados WHERE execucao_id = ? ORDER BY id", (execucao_id,)
        ).fetchall():
            falhas = conexao.execute(
                "SELECT tipo, mensagem FROM falhas WHERE resultado_id = ? ORDER BY id",
                (linha["id"],),
            )
            resultados.append(
                Resultado(
                    nome=linha["nome"],
                    metodo=linha["metodo"],
                    url=linha["url"],
                    status_http=linha["status_http"],
                    tempo_ms=linha["tempo_ms"],
                    falhas=[Falha(TipoFalha(f["tipo"]), f["mensagem"]) for f in falhas],
                )
            )
    return Execucao(execucao["api"], datetime.fromisoformat(execucao["iniciada_em"]), resultados)
