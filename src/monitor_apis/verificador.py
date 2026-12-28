"""Faz as requisições e compara cada resposta com o que foi cadastrado."""

import time
from datetime import UTC, datetime
from typing import Any

import httpx
from jsonschema import Draft202012Validator
from referencing.exceptions import Unresolvable

from . import regras
from .cadastro import Cadastro, Verificacao
from .resultados import Execucao, Falha, Resultado, TipoFalha

# Uma lista grande com o mesmo defeito geraria centenas de mensagens iguais.
MAXIMO_DE_MENSAGENS = 5


def _resumir(tipo: TipoFalha, mensagens: list[str]) -> list[Falha]:
    falhas = [Falha(tipo, mensagem) for mensagem in mensagens[:MAXIMO_DE_MENSAGENS]]
    restantes = len(mensagens) - len(falhas)
    if restantes:
        falhas.append(Falha(tipo, f"e mais {restantes} problema(s) do mesmo tipo"))
    return falhas


def _conferir_estrutura(estrutura: dict[str, Any], corpo: Any) -> list[str]:
    try:
        erros = sorted(
            Draft202012Validator(estrutura).iter_errors(corpo), key=lambda erro: erro.json_path
        )
    except Unresolvable as erro:
        return [f"o JSON Schema cita uma referência que não existe: {erro}"]
    return [f"{erro.json_path}: {erro.message}" for erro in erros]


def _conferir_corpo(verificacao: Verificacao, resposta: httpx.Response) -> list[Falha]:
    if verificacao.estrutura is None and not verificacao.regras:
        return []
    try:
        corpo = resposta.json()
    except ValueError:
        return [Falha(TipoFalha.ESTRUTURA, "a resposta não é um JSON válido")]

    if verificacao.estrutura is not None:
        problemas = _conferir_estrutura(verificacao.estrutura, corpo)
        if problemas:
            # Com a estrutura errada, as regras só repetiriam o mesmo problema.
            return _resumir(TipoFalha.ESTRUTURA, problemas)

    problemas = [p for regra in verificacao.regras for p in regras.aplicar(regra, corpo)]
    return _resumir(TipoFalha.REGRA, problemas)


def verificar(cliente: httpx.Client, url_base: str, verificacao: Verificacao) -> Resultado:
    url = url_base.rstrip("/") + verificacao.rota
    opcoes = {} if verificacao.corpo is None else {"json": verificacao.corpo}
    inicio = time.perf_counter()
    try:
        resposta = cliente.request(verificacao.metodo, url, **opcoes)
    except (httpx.HTTPError, httpx.InvalidURL) as erro:
        tempo_ms = (time.perf_counter() - inicio) * 1000
        if isinstance(erro, httpx.TimeoutException):
            mensagem = "a API não respondeu dentro do limite de espera"
        else:
            mensagem = f"não foi possível acessar a API: {erro}"
        falha = Falha(TipoFalha.DISPONIBILIDADE, mensagem)
        return Resultado(verificacao.nome, verificacao.metodo, url, None, tempo_ms, [falha])
    tempo_ms = (time.perf_counter() - inicio) * 1000

    falhas = []
    maximo = verificacao.tempo_maximo_ms
    if maximo is not None and tempo_ms > maximo:
        falhas.append(
            Falha(TipoFalha.TEMPO, f"respondeu em {tempo_ms:.0f} ms; o máximo é {maximo:g} ms")
        )
    if resposta.status_code != verificacao.status_esperado:
        falhas.append(
            Falha(
                TipoFalha.STATUS,
                f"respondeu {resposta.status_code}; o esperado é {verificacao.status_esperado}",
            )
        )
    else:
        falhas.extend(_conferir_corpo(verificacao, resposta))
    return Resultado(
        verificacao.nome, verificacao.metodo, url, resposta.status_code, tempo_ms, falhas
    )


def executar(cadastro: Cadastro, transporte: httpx.BaseTransport | None = None) -> Execucao:
    """Roda todas as verificações, em ordem. O transporte só é trocado nos testes."""
    iniciada_em = datetime.now(UTC)
    with httpx.Client(timeout=cadastro.limite_espera_s, transport=transporte) as cliente:
        resultados = [
            verificar(cliente, str(cadastro.url_base), verificacao)
            for verificacao in cadastro.verificacoes
        ]
    return Execucao(cadastro.nome, iniciada_em, resultados)
