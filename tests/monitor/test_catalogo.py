from datetime import UTC, datetime

import pytest

from monitor_apis import catalogo, historico
from monitor_apis.cadastro import Api, ErroCadastro, Verificacao, carregar
from monitor_apis.resultados import Execucao, Resultado

from .conftest import EXEMPLO

INICIO = datetime(2026, 1, 1, tzinfo=UTC)


def nomes(banco, api):
    return [v.dados.nome for v in catalogo.listar_verificacoes(banco, api.id)]


def test_importar_guarda_o_yaml_sem_perder_nada(banco):
    original = carregar(EXEMPLO)
    api_id = catalogo.importar(banco, original)
    [api] = catalogo.listar_apis(banco)
    assert api.dados == Api(**original.model_dump(exclude={"verificacoes"}))
    guardadas = catalogo.listar_verificacoes(banco, api_id)
    assert [v.dados for v in guardadas] == original.verificacoes
    assert all(v.ativa for v in guardadas)


def test_importar_de_novo_atualiza_e_mantem_as_pausas(banco, api, dados):
    um = catalogo.listar_verificacoes(banco, api.id)[0]
    catalogo.definir_ativa(banco, um.id, False)
    novo = dados.model_copy(
        update={"intervalo_s": 30, "verificacoes": [Verificacao(nome="Um", rota="/outra")]}
    )
    assert catalogo.importar(banco, novo) == api.id
    assert catalogo.listar_apis(banco)[0].dados.intervalo_s == 30
    um, dois = catalogo.listar_verificacoes(banco, api.id)
    assert (um.dados.rota, um.ativa) == ("/outra", False)
    assert dois.dados.nome == "Dois"


def test_nomes_repetidos_sao_recusados(banco, api):
    with pytest.raises(ErroCadastro, match="Já existe uma API"):
        catalogo.salvar_api(banco, api.dados)
    with pytest.raises(ErroCadastro, match="Já existe uma verificação"):
        catalogo.salvar_verificacao(banco, api.id, Verificacao(nome="Um", rota="/"))
    dois = catalogo.listar_verificacoes(banco, api.id)[1]
    with pytest.raises(ErroCadastro):
        catalogo.salvar_verificacao(banco, api.id, Verificacao(nome="Um", rota="/"), dois.id)
    assert nomes(banco, api) == ["Um", "Dois"]


def test_historico_acompanha_a_mudanca_de_nome(banco, api):
    resultado = Resultado("Um", "GET", "http://x", 200, 1.0)
    historico.salvar(banco, Execucao("API", INICIO, [resultado]))
    historico.salvar(banco, Execucao("Outra API", INICIO, [resultado]))

    um = catalogo.listar_verificacoes(banco, api.id)[0]
    catalogo.salvar_verificacao(banco, api.id, Verificacao(nome="Novo", rota="/"), um.id)
    catalogo.salvar_api(banco, api.dados.model_copy(update={"nome": "API nova"}), api.id)

    assert [m.nome for m in historico.medicoes(banco, "API nova", INICIO)] == ["Novo"]
    assert historico.medicoes(banco, "API", INICIO) == []
    assert [m.nome for m in historico.medicoes(banco, "Outra API", INICIO)] == ["Um"]
