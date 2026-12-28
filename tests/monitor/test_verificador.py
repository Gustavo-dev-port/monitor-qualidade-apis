import httpx
import pytest

from monitor_apis.cadastro import Cadastro
from monitor_apis.resultados import TipoFalha
from monitor_apis.verificador import executar


def rodar(responder, url_base="http://api.teste/v1/", **opcoes):
    """Verifica uma API simulada, sem usar a rede."""
    cadastro = Cadastro(
        nome="API", url_base=url_base, verificacoes=[{"nome": "Teste", "rota": "/itens"} | opcoes]
    )
    [resultado] = executar(cadastro, httpx.MockTransport(responder)).resultados
    return resultado


def tipos(resultado):
    return [falha.tipo for falha in resultado.falhas]


def test_resposta_correta_passa():
    resultado = rodar(lambda _: httpx.Response(200, json={"id": 1}), estrutura={"type": "object"})
    assert resultado.passou
    assert resultado.status_http == 200
    assert resultado.url == "http://api.teste/v1/itens"


def test_envia_metodo_e_corpo():
    recebidas = []

    def responder(requisicao):
        recebidas.append((requisicao.method, requisicao.content))
        return httpx.Response(200)

    rodar(responder, metodo="POST", corpo={"a": 1})
    assert recebidas == [("POST", b'{"a":1}')]


def test_status_diferente_nao_gera_falhas_em_cascata():
    resultado = rodar(lambda _: httpx.Response(500, text="erro"), estrutura={"type": "object"})
    assert tipos(resultado) == [TipoFalha.STATUS]


def test_redirecionamento_nao_e_seguido():
    resultado = rodar(lambda _: httpx.Response(302, headers={"location": "/outra"}))
    assert tipos(resultado) == [TipoFalha.STATUS]


def test_tempo_acima_do_maximo():
    resultado = rodar(lambda _: httpx.Response(200), tempo_maximo_ms=0.0001)
    assert tipos(resultado) == [TipoFalha.TEMPO]


@pytest.mark.parametrize(
    ("erro", "mensagem"),
    [
        (httpx.ConnectError("recusada"), "não foi possível acessar a API: recusada"),
        (httpx.ReadTimeout("tempo"), "a API não respondeu dentro do limite de espera"),
    ],
)
def test_api_fora_do_ar(erro, mensagem):
    def responder(_):
        raise erro

    resultado = rodar(responder)
    assert resultado.status_http is None
    assert tipos(resultado) == [TipoFalha.DISPONIBILIDADE]
    assert resultado.falhas[0].mensagem == mensagem


def test_resposta_que_nao_e_json():
    resultado = rodar(lambda _: httpx.Response(200, text="<html>"), estrutura={"type": "object"})
    assert tipos(resultado) == [TipoFalha.ESTRUTURA]


def test_estrutura_errada_informa_o_caminho_e_nao_confere_as_regras():
    resultado = rodar(
        lambda _: httpx.Response(200, json=[{"preco": "R$ 1"}]),
        estrutura={"items": {"properties": {"preco": {"type": "number"}}}},
        regras=[{"tipo": "minimo", "campo": "preco", "valor": 0}],
    )
    assert tipos(resultado) == [TipoFalha.ESTRUTURA]
    assert resultado.falhas[0].mensagem.startswith("$[0].preco:")


def test_referencia_inexistente_no_schema_vira_falha():
    resultado = rodar(lambda _: httpx.Response(200, json={}), estrutura={"$ref": "#/$defs/nada"})
    assert tipos(resultado) == [TipoFalha.ESTRUTURA]


def test_regra_violada():
    resultado = rodar(
        lambda _: httpx.Response(200, json={"n": -1}),
        regras=[{"tipo": "minimo", "campo": "n", "valor": 0}],
    )
    assert tipos(resultado) == [TipoFalha.REGRA]


def test_muitos_problemas_iguais_sao_resumidos():
    resultado = rodar(
        lambda _: httpx.Response(200, json=[{"n": -1}] * 100),
        regras=[{"tipo": "minimo", "campo": "n", "valor": 0}],
    )
    assert len(resultado.falhas) == 6
    assert resultado.falhas[-1].mensagem == "e mais 95 problema(s) do mesmo tipo"
