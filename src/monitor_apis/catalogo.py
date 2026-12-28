"""APIs e verificações cadastradas no banco."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .banco import abrir
from .cadastro import Api, Cadastro, ErroCadastro, Verificacao


@dataclass(frozen=True)
class ApiCadastrada:
    id: int
    dados: Api


@dataclass(frozen=True)
class VerificacaoCadastrada:
    id: int
    ativa: bool
    dados: Verificacao


def listar_apis(caminho: Path) -> list[ApiCadastrada]:
    with abrir(caminho) as conexao:
        return [
            ApiCadastrada(
                linha["id"],
                Api(
                    nome=linha["nome"],
                    url_base=linha["url_base"],
                    limite_espera_s=linha["limite_espera_s"],
                    intervalo_s=linha["intervalo_s"],
                    falhas_para_alertar=linha["falhas_para_alertar"],
                ),
            )
            for linha in conexao.execute("SELECT * FROM apis ORDER BY nome")
        ]


def listar_verificacoes(caminho: Path, api_id: int) -> list[VerificacaoCadastrada]:
    with abrir(caminho) as conexao:
        return [
            VerificacaoCadastrada(
                linha["id"],
                bool(linha["ativa"]),
                Verificacao.model_validate_json(linha["definicao"]),
            )
            for linha in conexao.execute(
                "SELECT * FROM verificacoes WHERE api_id = ? ORDER BY id", (api_id,)
            )
        ]


def _valores(api: Api) -> tuple[str, str, float, int, int]:
    return (
        api.nome,
        str(api.url_base),
        api.limite_espera_s,
        api.intervalo_s,
        api.falhas_para_alertar,
    )


def _inserir_api(conexao: sqlite3.Connection, api: Api) -> int:
    return conexao.execute(
        """
        INSERT INTO apis (nome, url_base, limite_espera_s, intervalo_s, falhas_para_alertar)
        VALUES (?, ?, ?, ?, ?)
        """,
        _valores(api),
    ).lastrowid


def _atualizar_api(conexao: sqlite3.Connection, api_id: int, api: Api) -> None:
    nome_anterior = conexao.execute("SELECT nome FROM apis WHERE id = ?", (api_id,)).fetchone()[0]
    conexao.execute(
        """
        UPDATE apis SET nome = ?, url_base = ?, limite_espera_s = ?, intervalo_s = ?,
                        falhas_para_alertar = ?
        WHERE id = ?
        """,
        (*_valores(api), api_id),
    )
    if api.nome != nome_anterior:
        # O histórico acompanha a API quando ela muda de nome.
        conexao.execute("UPDATE execucoes SET api = ? WHERE api = ?", (api.nome, nome_anterior))


def _inserir_verificacao(conexao: sqlite3.Connection, api_id: int, verificacao: Verificacao) -> int:
    return conexao.execute(
        "INSERT INTO verificacoes (api_id, nome, definicao) VALUES (?, ?, ?)",
        (api_id, verificacao.nome, verificacao.model_dump_json()),
    ).lastrowid


def _atualizar_verificacao(
    conexao: sqlite3.Connection, verificacao_id: int, verificacao: Verificacao
) -> None:
    anterior = conexao.execute(
        """
        SELECT v.nome, a.nome AS api FROM verificacoes v JOIN apis a ON a.id = v.api_id
        WHERE v.id = ?
        """,
        (verificacao_id,),
    ).fetchone()
    conexao.execute(
        "UPDATE verificacoes SET nome = ?, definicao = ? WHERE id = ?",
        (verificacao.nome, verificacao.model_dump_json(), verificacao_id),
    )
    if verificacao.nome != anterior["nome"]:
        conexao.execute(
            """
            UPDATE resultados SET nome = ?
            WHERE nome = ? AND execucao_id IN (SELECT id FROM execucoes WHERE api = ?)
            """,
            (verificacao.nome, anterior["nome"], anterior["api"]),
        )


def salvar_api(caminho: Path, api: Api, api_id: int | None = None) -> int:
    """Inclui uma API ou, se o id for informado, altera a que já existe."""
    try:
        with abrir(caminho) as conexao:
            if api_id is None:
                return _inserir_api(conexao, api)
            _atualizar_api(conexao, api_id, api)
            return api_id
    except sqlite3.IntegrityError as erro:
        raise ErroCadastro(f"Já existe uma API chamada {api.nome}") from erro


def salvar_verificacao(
    caminho: Path, api_id: int, verificacao: Verificacao, verificacao_id: int | None = None
) -> int:
    """Inclui uma verificação ou, se o id for informado, altera a que já existe."""
    try:
        with abrir(caminho) as conexao:
            if verificacao_id is None:
                return _inserir_verificacao(conexao, api_id, verificacao)
            _atualizar_verificacao(conexao, verificacao_id, verificacao)
            return verificacao_id
    except sqlite3.IntegrityError as erro:
        raise ErroCadastro(f"Já existe uma verificação chamada {verificacao.nome}") from erro


def definir_ativa(caminho: Path, verificacao_id: int, ativa: bool) -> None:
    with abrir(caminho) as conexao:
        conexao.execute("UPDATE verificacoes SET ativa = ? WHERE id = ?", (ativa, verificacao_id))
        if not ativa:
            # Pausada, ela nunca voltaria a passar, e o alerta ficaria aberto para sempre.
            conexao.execute(
                """
                UPDATE alertas SET encerrado_em = ?
                WHERE verificacao_id = ? AND encerrado_em IS NULL
                """,
                (datetime.now(UTC).isoformat(), verificacao_id),
            )


def importar(caminho: Path, cadastro: Cadastro) -> int:
    """Copia um cadastro YAML para o banco.

    O que tem o mesmo nome é atualizado. As pausas são mantidas, e nada é apagado.
    """
    with abrir(caminho) as conexao:
        linha = conexao.execute("SELECT id FROM apis WHERE nome = ?", (cadastro.nome,)).fetchone()
        if linha is None:
            api_id = _inserir_api(conexao, cadastro)
        else:
            api_id = linha["id"]
            _atualizar_api(conexao, api_id, cadastro)
        for verificacao in cadastro.verificacoes:
            existente = conexao.execute(
                "SELECT id FROM verificacoes WHERE api_id = ? AND nome = ?",
                (api_id, verificacao.nome),
            ).fetchone()
            if existente is None:
                _inserir_verificacao(conexao, api_id, verificacao)
            else:
                _atualizar_verificacao(conexao, existente["id"], verificacao)
    return api_id


def reservar(caminho: Path, api: ApiCadastrada, agora: float) -> bool:
    """Diz se chegou a hora de verificar a API e, se sim, já marca o horário.

    Conferir e marcar no mesmo UPDATE impede que dois processos do monitor
    façam a mesma verificação.
    """
    with abrir(caminho) as conexao:
        cursor = conexao.execute(
            """
            UPDATE apis SET ultimo_agendamento = :agora
            WHERE id = :id AND (
                ultimo_agendamento IS NULL
                OR ultimo_agendamento <= :agora - intervalo_s
                OR ultimo_agendamento > :agora  -- o relógio do computador foi atrasado
            )
            """,
            {"agora": agora, "id": api.id},
        )
        return cursor.rowcount == 1
