import time

import pytest

from restaurante_api.falhas import Falha

ROTAS = ["/produtos", "/produtos/1", "/estoque", "/estoque/1", "/pedidos", "/pedidos/1"]


def ligar(cliente, falha, ativa=True):
    resposta = cliente.put(f"/falhas/{falha}", json={"ativa": ativa})
    assert resposta.status_code == 200


@pytest.fixture
def cliente(cliente_falhas):
    """Cliente com o modo de falha disponível e um pedido já criado."""
    itens = [{"produto_id": 1, "quantidade": 2}]
    assert cliente_falhas.post("/pedidos", json={"itens": itens}).status_code == 201
    return cliente_falhas


def respostas(cliente):
    return {rota: (r.status_code, r.json()) for rota in ROTAS for r in [cliente.get(rota)]}


def test_falhas_comecam_desligadas(cliente):
    estados = cliente.get("/falhas").json()
    assert {estado["falha"] for estado in estados} == set(Falha)
    assert not any(estado["ativa"] for estado in estados)


@pytest.mark.parametrize("rota", ["/produtos", "/produtos/1"])
def test_erro_500(cliente, rota):
    ligar(cliente, Falha.ERRO_500)
    assert cliente.get(rota).status_code == 500


def test_lentidao(cliente):
    ligar(cliente, Falha.LENTIDAO)
    inicio = time.perf_counter()
    assert cliente.get("/estoque").status_code == 200
    assert time.perf_counter() - inicio >= 0.19


def test_campo_ausente(cliente):
    ligar(cliente, Falha.CAMPO_AUSENTE)
    assert "preco" not in cliente.get("/produtos/1").json()
    assert all("preco" not in produto for produto in cliente.get("/produtos").json())


def test_tipo_errado(cliente):
    ligar(cliente, Falha.TIPO_ERRADO)
    assert cliente.get("/produtos/1").json()["preco"] == "R$ 42.90"


def test_total_incorreto(cliente):
    ligar(cliente, Falha.TOTAL_INCORRETO)
    pedido = cliente.get("/pedidos/1").json()
    assert pedido["total"] != sum(item["subtotal"] for item in pedido["itens"])


def test_estoque_negativo(cliente):
    ligar(cliente, Falha.ESTOQUE_NEGATIVO)
    assert all(item["quantidade"] < 0 for item in cliente.get("/estoque").json())


@pytest.mark.parametrize("falha", list(Falha))
def test_desligar_devolve_a_api_ao_estado_saudavel(cliente, falha):
    antes = respostas(cliente)
    ligar(cliente, falha)
    if falha is not Falha.LENTIDAO:
        assert respostas(cliente) != antes
    ligar(cliente, falha, ativa=False)
    assert respostas(cliente) == antes


def test_desligar_todas(cliente):
    antes = respostas(cliente)
    for falha in Falha:
        ligar(cliente, falha)
    assert cliente.delete("/falhas").status_code == 200
    assert respostas(cliente) == antes


def test_falhas_podem_ser_combinadas(cliente):
    ligar(cliente, Falha.CAMPO_AUSENTE)
    ligar(cliente, Falha.TIPO_ERRADO)
    assert cliente.get("/produtos").status_code == 200


def test_erros_reais_nao_sao_alterados(cliente):
    ligar(cliente, Falha.CAMPO_AUSENTE)
    assert cliente.get("/produtos/999").status_code == 404


def test_falha_desconhecida_responde_422(cliente):
    assert cliente.put("/falhas/inexistente", json={"ativa": True}).status_code == 422


def test_rotas_de_falha_nao_existem_por_padrao(criar_cliente):
    cliente = criar_cliente()
    assert cliente.get("/falhas").status_code == 404
    assert "/falhas" not in cliente.get("/openapi.json").json()["paths"]


def test_acesso_externo_nao_controla_falhas(criar_cliente):
    cliente = criar_cliente(host="192.168.0.10", modo_falha=True)
    assert cliente.put("/falhas/erro_500", json={"ativa": True}).status_code == 403
    assert cliente.get("/produtos").status_code == 200
