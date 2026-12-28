import pytest


def quantidade_em_estoque(cliente, produto_id):
    return cliente.get(f"/estoque/{produto_id}").json()["quantidade"]


def pedir(cliente, *itens):
    corpo = {"itens": [{"produto_id": p, "quantidade": q} for p, q in itens]}
    return cliente.post("/pedidos", json=corpo)


def test_comeca_com_um_pedido_de_exemplo(cliente):
    [pedido] = cliente.get("/pedidos").json()
    assert pedido["total"] == 121.5


def test_cria_pedido_com_total_e_baixa_o_estoque(cliente):
    resposta = pedir(cliente, (1, 2), (4, 3))
    assert resposta.status_code == 201
    pedido = resposta.json()
    assert pedido["status"] == "aberto"
    assert [item["subtotal"] for item in pedido["itens"]] == [85.8, 35.7]
    assert pedido["total"] == 121.5
    assert cliente.get(f"/pedidos/{pedido['id']}").json() == pedido
    assert cliente.get("/pedidos").json()[-1] == pedido
    assert quantidade_em_estoque(cliente, 1) == 18
    assert quantidade_em_estoque(cliente, 4) == 47


def test_soma_itens_repetidos_do_mesmo_produto(cliente):
    pedido = pedir(cliente, (1, 1), (1, 2)).json()
    assert len(pedido["itens"]) == 1
    assert pedido["itens"][0]["quantidade"] == 3


def test_pode_vender_ate_a_ultima_unidade(cliente):
    assert pedir(cliente, (2, 12)).status_code == 201
    assert quantidade_em_estoque(cliente, 2) == 0


def test_itens_repetidos_nao_burlam_o_limite_do_estoque(cliente):
    assert pedir(cliente, (2, 7), (2, 7)).status_code == 409
    assert quantidade_em_estoque(cliente, 2) == 12


@pytest.mark.parametrize(("segundo_item", "status"), [((2, 13), 409), ((999, 1), 404)])
def test_pedido_recusado_nao_altera_nada(cliente, segundo_item, status):
    antes = cliente.get("/pedidos").json()
    assert pedir(cliente, (1, 2), segundo_item).status_code == status
    assert quantidade_em_estoque(cliente, 1) == 20
    assert cliente.get("/pedidos").json() == antes


@pytest.mark.parametrize("quantidade", [0, -1, 1.5, "duas"])
def test_quantidade_invalida_responde_422(cliente, quantidade):
    assert pedir(cliente, (1, quantidade)).status_code == 422


def test_pedido_sem_itens_responde_422(cliente):
    assert pedir(cliente).status_code == 422


def test_cancelar_devolve_o_estoque_uma_unica_vez(cliente):
    pedido = pedir(cliente, (1, 5)).json()
    resposta = cliente.post(f"/pedidos/{pedido['id']}/cancelar")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "cancelado"
    assert cliente.post(f"/pedidos/{pedido['id']}/cancelar").status_code == 409
    assert quantidade_em_estoque(cliente, 1) == 20


def test_pedido_inexistente_responde_404(cliente):
    assert cliente.get("/pedidos/999").status_code == 404
    assert cliente.post("/pedidos/999/cancelar").status_code == 404
