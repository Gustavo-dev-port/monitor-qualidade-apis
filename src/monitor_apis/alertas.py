"""Alertas de falhas seguidas e avisos de recuperação.

Uma verificação tem no máximo um alerta aberto. Por isso, o aviso sai uma vez
quando o problema começa e outra quando termina, e não a cada verificação.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from .banco import abrir
from .catalogo import ApiCadastrada


@dataclass(frozen=True)
class Alerta:
    api: str
    verificacao: str
    mensagem: str
    aberto_em: datetime
    encerrado_em: datetime | None = None

    @property
    def duracao(self) -> timedelta | None:
        return None if self.encerrado_em is None else self.encerrado_em - self.aberto_em


CONSULTA = """
SELECT p.nome AS api, v.nome AS verificacao, a.mensagem, a.aberto_em, a.encerrado_em
FROM alertas a JOIN verificacoes v ON v.id = a.verificacao_id JOIN apis p ON p.id = v.api_id
"""


def _para_alerta(linha) -> Alerta:
    encerrado_em = linha["encerrado_em"]
    return Alerta(
        api=linha["api"],
        verificacao=linha["verificacao"],
        mensagem=linha["mensagem"],
        aberto_em=datetime.fromisoformat(linha["aberto_em"]),
        encerrado_em=datetime.fromisoformat(encerrado_em) if encerrado_em else None,
    )


def atualizar(caminho: Path, api: ApiCadastrada, quando: datetime) -> list[Alerta]:
    """Abre e encerra alertas conforme o histórico. Devolve só o que mudou."""
    momento = quando.isoformat()
    mudancas = []
    with abrir(caminho) as conexao:
        # Reserva a escrita antes de ler, para dois processos não abrirem o mesmo alerta.
        conexao.execute("BEGIN IMMEDIATE")
        verificacoes = conexao.execute(
            """
            SELECT v.id, v.nome, a.id AS alerta_id
            FROM verificacoes v
            LEFT JOIN alertas a ON a.verificacao_id = v.id AND a.encerrado_em IS NULL
            WHERE v.api_id = ? AND v.ativa ORDER BY v.id
            """,
            (api.id,),
        ).fetchall()
        for verificacao in verificacoes:
            # A primeira falha de cada resultado; NULL quando ele passou.
            ultimas = [
                linha["mensagem"]
                for linha in conexao.execute(
                    """
                    SELECT (
                        SELECT f.mensagem FROM falhas f
                        WHERE f.resultado_id = r.id ORDER BY f.id LIMIT 1
                    ) AS mensagem
                    FROM execucoes e JOIN resultados r ON r.execucao_id = e.id
                    WHERE e.api = ? AND r.nome = ?
                    ORDER BY e.iniciada_em DESC, r.id DESC LIMIT ?
                    """,
                    (api.dados.nome, verificacao["nome"], api.dados.falhas_para_alertar),
                )
            ]
            alerta_id = verificacao["alerta_id"]
            if alerta_id is None:
                if len(ultimas) < api.dados.falhas_para_alertar or None in ultimas:
                    continue
                alerta_id = conexao.execute(
                    "INSERT INTO alertas (verificacao_id, mensagem, aberto_em) VALUES (?, ?, ?)",
                    (verificacao["id"], ultimas[0], momento),
                ).lastrowid
            elif ultimas and ultimas[0] is None:
                conexao.execute(
                    "UPDATE alertas SET encerrado_em = ? WHERE id = ?", (momento, alerta_id)
                )
            else:
                continue
            linha = conexao.execute(CONSULTA + "WHERE a.id = ?", (alerta_id,)).fetchone()
            mudancas.append(_para_alerta(linha))
    return mudancas


def abertos(caminho: Path) -> list[Alerta]:
    """Alertas abertos de todas as APIs, do mais antigo para o mais recente."""
    with abrir(caminho) as conexao:
        linhas = conexao.execute(CONSULTA + "WHERE a.encerrado_em IS NULL ORDER BY a.id")
        return [_para_alerta(linha) for linha in linhas]


def recentes(caminho: Path, api_id: int, limite: int = 10) -> list[Alerta]:
    """Últimos alertas de uma API, abertos ou encerrados."""
    with abrir(caminho) as conexao:
        linhas = conexao.execute(
            CONSULTA + "WHERE p.id = ? ORDER BY a.id DESC LIMIT ?", (api_id, limite)
        )
        return [_para_alerta(linha) for linha in linhas]


def descrever_duracao(duracao: timedelta) -> str:
    segundos = max(round(duracao.total_seconds()), 0)
    if segundos < 60:
        return f"{segundos} s"
    minutos = segundos // 60
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60} h {minutos % 60} min"


def descrever(alerta: Alerta) -> str:
    alvo = f"{alerta.api} / {alerta.verificacao}"
    if alerta.duracao is None:
        return f"ALERTA: {alvo} está falhando. {alerta.mensagem}"
    return f"RECUPERADA: {alvo} voltou ao normal após {descrever_duracao(alerta.duracao)} em alerta"
