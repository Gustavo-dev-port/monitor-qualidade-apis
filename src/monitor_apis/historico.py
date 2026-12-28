"""Histórico das execuções em SQLite."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .banco import abrir
from .resultados import Execucao, Falha, Resultado, TipoFalha


@dataclass(frozen=True)
class ResumoExecucao:
    id: int
    api: str
    iniciada_em: datetime
    total: int
    reprovadas: int


@dataclass(frozen=True)
class Medicao:
    """O resultado de uma verificação em um momento do histórico."""

    nome: str
    quando: datetime
    status_http: int | None
    tempo_ms: float
    falhas: list[Falha]


def salvar(caminho: Path, execucao: Execucao) -> int:
    with abrir(caminho) as conexao:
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
    with abrir(caminho) as conexao:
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
    with abrir(caminho) as conexao:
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


def medicoes(caminho: Path, api: str, desde: datetime) -> list[Medicao]:
    """Medições de uma API a partir de um momento, da mais antiga para a mais recente."""
    filtro = "e.api = ? AND e.iniciada_em >= ?"
    valores = (api, desde.astimezone(UTC).isoformat())
    with abrir(caminho) as conexao:
        falhas: dict[int, list[Falha]] = {}
        for linha in conexao.execute(
            f"""
            SELECT f.resultado_id, f.tipo, f.mensagem
            FROM execucoes e JOIN resultados r ON r.execucao_id = e.id
            JOIN falhas f ON f.resultado_id = r.id
            WHERE {filtro} ORDER BY f.id
            """,
            valores,
        ):
            falha = Falha(TipoFalha(linha["tipo"]), linha["mensagem"])
            falhas.setdefault(linha["resultado_id"], []).append(falha)
        return [
            Medicao(
                nome=linha["nome"],
                quando=datetime.fromisoformat(linha["iniciada_em"]),
                status_http=linha["status_http"],
                tempo_ms=linha["tempo_ms"],
                falhas=falhas.get(linha["id"], []),
            )
            for linha in conexao.execute(
                f"""
                SELECT r.id, r.nome, e.iniciada_em, r.status_http, r.tempo_ms
                FROM execucoes e JOIN resultados r ON r.execucao_id = e.id
                WHERE {filtro} ORDER BY e.iniciada_em, r.id
                """,
                valores,
            )
        ]
