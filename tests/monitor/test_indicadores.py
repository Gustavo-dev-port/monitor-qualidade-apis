from datetime import UTC, datetime, timedelta

import pytest

from monitor_apis import historico
from monitor_apis.historico import Medicao
from monitor_apis.indicadores import calcular, percentil, por_verificacao, reduzir
from monitor_apis.painel.saude import porcentagem
from monitor_apis.resultados import Execucao, Falha, Resultado, TipoFalha

INICIO = datetime(2026, 1, 1, tzinfo=UTC)


def medir(tempo=10.0, tipo=None, status=200, nome="A"):
    return Medicao(nome, INICIO, status, tempo, [Falha(tipo, "x")] if tipo else [])


def test_disponibilidade_conta_so_conexao_e_codigo_http():
    resumo = calcular(
        [
            medir(10),
            medir(20, TipoFalha.TEMPO),
            medir(30, TipoFalha.STATUS, 500),
            medir(9000, TipoFalha.DISPONIBILIDADE, None),
        ]
    )
    assert resumo.disponibilidade == 0.5
    assert resumo.sem_falhas == 0.25
    # A medição sem resposta não entra nos tempos.
    assert (resumo.mediana_ms, resumo.p95_ms) == (20, 30)


def test_sem_nenhuma_resposta():
    resumo = calcular([medir(1, TipoFalha.DISPONIBILIDADE, None)])
    assert (resumo.mediana_ms, resumo.p95_ms) == (None, None)


def test_percentil():
    assert percentil(range(1, 101), 0.95) == 95
    assert percentil([7], 0.95) == 7


@pytest.mark.parametrize(
    ("fracao", "texto"), [(1, "100,0%"), (0.9999, "99,9%"), (0.5, "50,0%"), (0, "0,0%")]
)
def test_porcentagem_nunca_arredonda_para_cima(fracao, texto):
    assert porcentagem(fracao) == texto


def test_agrupa_por_verificacao():
    grupos = por_verificacao([medir(nome="B"), medir(nome="A"), medir(nome="B")])
    assert {nome: len(itens) for nome, itens in grupos.items()} == {"B": 2, "A": 1}


def test_medicoes_filtra_por_api_e_periodo(banco):
    falhas = [Falha(TipoFalha.TEMPO, "lento"), Falha(TipoFalha.REGRA, "errado")]
    for horas in range(3):
        quando = INICIO + timedelta(hours=horas)
        historico.salvar(
            banco, Execucao("A", quando, [Resultado("x", "GET", "u", 200, horas, falhas)])
        )
    historico.salvar(banco, Execucao("B", INICIO, [Resultado("y", "GET", "u", 200, 1)]))
    medicoes = historico.medicoes(banco, "A", INICIO + timedelta(hours=1))
    assert [m.tempo_ms for m in medicoes] == [1, 2]
    assert medicoes[0].falhas == falhas
    assert medicoes[0].quando == INICIO + timedelta(hours=1)


def test_reduzir_mantem_falhas_e_picos():
    medicoes = [medir(tempo) for tempo in range(100)]
    medicoes[42] = medir(1, TipoFalha.STATUS, 500)
    reduzidas = reduzir(medicoes, 10)
    assert len(reduzidas) == 10
    assert medicoes[42] in reduzidas
    assert reduzidas[-1].tempo_ms == 99
    assert reduzir(medicoes, 100) == medicoes
