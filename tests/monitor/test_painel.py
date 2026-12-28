from datetime import UTC, datetime

import pytest
from streamlit.testing.v1 import AppTest

from monitor_apis import alertas, catalogo, historico
from monitor_apis.agendador import PAGINA_DO_DASHBOARD
from monitor_apis.resultados import Execucao, Falha, Resultado, TipoFalha


@pytest.fixture
def abrir(banco, monkeypatch):
    monkeypatch.setenv("MONITOR_BANCO", str(banco))

    def _abrir():
        pagina = AppTest.from_file(str(PAGINA_DO_DASHBOARD), default_timeout=30).run()
        assert not pagina.exception
        return pagina

    return _abrir


def campo(elementos, rotulo, posicao=0):
    return [e for e in elementos if e.label == rotulo][posicao]


def test_cadastra_a_primeira_api(abrir, banco):
    pagina = abrir()
    assert "Nenhuma API cadastrada" in pagina.info[0].value
    campo(pagina.text_input, "Nome da API").input("Loja")
    campo(pagina.text_input, "Endereço base").input("http://127.0.0.1:1")
    campo(pagina.button, "Salvar API").click().run()
    assert not pagina.exception
    assert pagina.success[0].value == "API Loja salva."
    assert catalogo.listar_apis(banco)[0].dados.nome == "Loja"


def test_endereco_invalido_mostra_o_erro_e_nao_grava(abrir, banco):
    pagina = abrir()
    campo(pagina.text_input, "Nome da API").input("Loja")
    campo(pagina.text_input, "Endereço base").input("endereço errado")
    campo(pagina.button, "Salvar API").click().run()
    assert pagina.error[0].value.startswith("url_base:")
    assert catalogo.listar_apis(banco) == []


def test_verificar_agora_mostra_indicadores_e_falhas(abrir, api):
    pagina = abrir()
    assert "Ainda não há medições" in pagina.info[0].value
    campo(pagina.button, "Verificar agora").click().run()
    assert not pagina.exception
    indicadores = {metrica.label: metrica.value for metrica in pagina.metric}
    assert indicadores == {
        "Disponibilidade": "0,0%",
        "Sem falhas": "0,0%",
        "Tempo mediano": "sem resposta",
        "Tempo p95": "sem resposta",
    }
    verificacoes, falhas = (tabela.value for tabela in pagina.dataframe)
    assert list(verificacoes["Verificação"]) == ["Um", "Dois"]
    assert set(falhas["Tipo"]) == {"disponibilidade"}


def test_pausa_e_retoma(abrir, banco, api):
    pagina = abrir()
    campo(pagina.toggle, "Ativa").set_value(False).run()
    assert not pagina.exception
    assert [v.ativa for v in catalogo.listar_verificacoes(banco, api.id)] == [False, True]
    campo(pagina.toggle, "Ativa").set_value(True).run()
    assert [v.ativa for v in catalogo.listar_verificacoes(banco, api.id)] == [True, True]


def test_edita_uma_verificacao(abrir, banco, api):
    pagina = abrir()
    campo(pagina.text_input, "Rota").input("/nova")
    campo(pagina.text_area, "Regras de negócio (lista em JSON)").input(
        '[{"tipo": "minimo", "campo": "n", "valor": 0}]'
    )
    campo(pagina.button, "Salvar verificação").click().run()
    assert not pagina.exception
    um = catalogo.listar_verificacoes(banco, api.id)[0].dados
    assert (um.nome, um.rota, um.regras[0].campo) == ("Um", "/nova", "n")


def test_inclui_uma_verificacao(abrir, banco, api):
    pagina = abrir()
    campo(pagina.text_input, "Nome da verificação", -1).input("Três")
    campo(pagina.button, "Salvar verificação", -1).click().run()
    assert not pagina.exception
    nomes = [v.dados.nome for v in catalogo.listar_verificacoes(banco, api.id)]
    assert nomes == ["Um", "Dois", "Três"]


def test_json_invalido_nao_grava(abrir, banco, api):
    antes = catalogo.listar_verificacoes(banco, api.id)
    pagina = abrir()
    campo(pagina.text_area, "Estrutura da resposta (JSON Schema)").input("{errado")
    campo(pagina.button, "Salvar verificação").click().run()
    assert "Estrutura: JSON inválido" in pagina.error[0].value
    assert catalogo.listar_verificacoes(banco, api.id) == antes


def test_mostra_o_alerta_aberto_como_texto_simples(abrir, banco, api):
    falha = Falha(TipoFalha.REGRA, "**valor** inesperado")
    agora = datetime.now(UTC)
    for _ in range(3):
        resultado = Resultado("Um", "GET", "http://x", 200, 1.0, [falha])
        historico.salvar(banco, Execucao("API", agora, [resultado]))
    alertas.atualizar(banco, api, agora)
    pagina = abrir()
    assert "API / Um, desde" in pagina.text[0].value
    assert "**valor** inesperado" in pagina.text[0].value
    tabela_de_alertas = pagina.dataframe[1].value
    assert list(tabela_de_alertas["Verificação"]) == ["Um"]
