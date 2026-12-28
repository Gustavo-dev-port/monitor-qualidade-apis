from datetime import UTC, datetime

import pytest

from monitor_apis import historico, relatorio
from monitor_apis.resultados import Execucao, Falha, Resultado, TipoFalha


@pytest.fixture
def execucao():
    falhas = [Falha(TipoFalha.TEMPO, "lento"), Falha(TipoFalha.REGRA, "<script>alert(1)</script>")]
    return Execucao(
        "API",
        datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
        [
            Resultado("Boa", "GET", "http://api/a", 200, 10.0),
            Resultado("Ruim", "GET", "http://api/b", 200, 30.0, falhas),
            Resultado("Fora", "GET", "http://api/c", None, 9000.0, falhas[:1]),
        ],
    )


def test_indicadores(execucao):
    assert (execucao.total, execucao.aprovadas, execucao.reprovadas) == (3, 1, 2)
    assert execucao.tempo_mediano_ms == 20.0


def test_salva_e_carrega_sem_perder_dados(tmp_path, execucao):
    banco = tmp_path / "monitor.db"
    execucao_id = historico.salvar(banco, execucao)
    assert historico.carregar(banco, execucao_id) == execucao
    assert historico.carregar(banco, 999) is None


def test_lista_da_mais_recente_para_a_mais_antiga(tmp_path, execucao):
    banco = tmp_path / "monitor.db"
    for _ in range(3):
        historico.salvar(banco, execucao)
    resumos = historico.listar(banco, limite=2)
    assert [resumo.id for resumo in resumos] == [3, 2]
    # A verificação "Ruim" tem duas falhas, mas conta uma vez só.
    assert (resumos[0].total, resumos[0].reprovadas) == (3, 2)


def test_relatorio_mostra_as_falhas_e_escapa_html(execucao):
    html = relatorio.gerar(execucao, 7)
    assert "2 de 3 verificações com falha" in html
    assert "Execução 7" in html
    assert "sem resposta" in html
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_relatorio_sem_falhas(execucao):
    boa = Execucao("API", execucao.iniciada_em, execucao.resultados[:1])
    html = relatorio.gerar(boa, 1)
    assert "Nenhuma falha encontrada" in html
    assert "<h2>Falhas</h2>" not in html


def test_relatorio_com_a_api_toda_fora_do_ar(execucao):
    fora = Execucao("API", execucao.iniciada_em, execucao.resultados[2:])
    assert "<dd>sem resposta</dd>" in relatorio.gerar(fora, 1)
