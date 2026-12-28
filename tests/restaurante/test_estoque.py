import pytest


def test_lista_o_estoque(cliente):
    resposta = cliente.get("/estoque")
    assert resposta.status_code == 200
    assert resposta.json()[0] == {"produto_id": 1, "nome": "Feijoada", "quantidade": 20}


def test_define_a_quantidade(cliente):
    resposta = cliente.put("/estoque/1", json={"quantidade": 7})
    assert resposta.status_code == 200
    assert cliente.get("/estoque/1").json()["quantidade"] == 7


@pytest.mark.parametrize("quantidade", [-1, 1.5, None])
def test_quantidade_invalida_responde_422(cliente, quantidade):
    assert cliente.put("/estoque/1", json={"quantidade": quantidade}).status_code == 422
    assert cliente.get("/estoque/1").json()["quantidade"] == 20


def test_produto_inexistente_responde_404(cliente):
    assert cliente.get("/estoque/999").status_code == 404
    assert cliente.put("/estoque/999", json={"quantidade": 1}).status_code == 404
