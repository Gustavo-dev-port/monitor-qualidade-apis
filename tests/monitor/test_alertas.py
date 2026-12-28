import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from monitor_apis import alertas, catalogo, historico
from monitor_apis.cadastro import Api
from monitor_apis.resultados import Execucao, Falha, Resultado, TipoFalha

INICIO = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def rodar(banco, api):
    """Grava uma execução por texto: "x" falhou, "." passou. Devolve os avisos de cada uma."""
    relogio = iter(range(1000))

    def _rodar(situacoes, nome="Um"):
        avisos = []
        for situacao in situacoes:
            quando = INICIO + timedelta(minutes=next(relogio))
            falhas = [Falha(TipoFalha.STATUS, "respondeu 500")] if situacao == "x" else []
            resultado = Resultado(nome, "GET", "http://x", 200, 1.0, falhas)
            historico.salvar(banco, Execucao("API", quando, [resultado]))
            mudancas = alertas.atualizar(banco, api, quando)
            avisos.append([alertas.descrever(alerta).split(":")[0] for alerta in mudancas])
        return avisos

    return _rodar


def test_alerta_uma_vez_e_avisa_a_recuperacao_uma_vez(rodar):
    assert rodar("xxxxx..") == [[], [], ["ALERTA"], [], [], ["RECUPERADA"], []]


def test_falhas_isoladas_nao_geram_alerta(rodar):
    assert rodar("xx.xx.xx") == [[]] * 8


def test_problema_que_volta_gera_um_novo_alerta(rodar, banco, api):
    assert rodar("xxx.xxx")[-1] == ["ALERTA"]
    novo, antigo = alertas.recentes(banco, api.id)
    assert novo.duracao is None
    assert antigo.duracao == timedelta(minutes=1)
    assert alertas.abertos(banco) == [novo]


def test_verificacoes_nao_se_misturam(rodar, banco):
    assert rodar("xx", "Um") + rodar("x", "Dois") == [[], [], []]
    assert rodar("x", "Um") == [["ALERTA"]]
    assert rodar(".", "Dois") == [[]]
    assert [alerta.verificacao for alerta in alertas.abertos(banco)] == ["Um"]


def test_limite_configurado_por_api(rodar, banco, api):
    catalogo.salvar_api(banco, api.dados.model_copy(update={"falhas_para_alertar": 1}), api.id)
    [atual] = catalogo.listar_apis(banco)
    resultado = Resultado("Um", "GET", "u", 500, 1.0, [Falha(TipoFalha.STATUS, "erro")])
    historico.salvar(banco, Execucao("API", INICIO, [resultado]))
    [alerta] = alertas.atualizar(banco, atual, INICIO)
    assert alertas.descrever(alerta) == "ALERTA: API / Um está falhando. erro"


def test_pausar_encerra_o_alerta(rodar, banco, api):
    rodar("xxx")
    um = catalogo.listar_verificacoes(banco, api.id)[0]
    catalogo.definir_ativa(banco, um.id, False)
    assert alertas.abertos(banco) == []


@pytest.mark.parametrize(
    ("segundos", "texto"), [(0, "0 s"), (59, "59 s"), (60, "1 min"), (3600 * 25 + 60, "25 h 1 min")]
)
def test_duracao(segundos, texto):
    assert alertas.descrever_duracao(timedelta(seconds=segundos)) == texto


def test_banco_da_etapa_3_e_atualizado_sem_perder_dados(banco):
    conexao = sqlite3.connect(banco)
    conexao.executescript(
        """
        CREATE TABLE apis (
            id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, url_base TEXT NOT NULL,
            limite_espera_s REAL NOT NULL, intervalo_s INTEGER NOT NULL, ultimo_agendamento REAL
        );
        INSERT INTO apis VALUES (1, 'Antiga', 'http://127.0.0.1:1/', 10, 60, NULL);
        """
    )
    conexao.close()
    [api] = catalogo.listar_apis(banco)
    assert api.dados == Api(nome="Antiga", url_base="http://127.0.0.1:1", falhas_para_alertar=3)
