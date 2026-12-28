import pytest

from monitor_apis.cadastro import RegraMinimo, RegraSoma
from monitor_apis.regras import aplicar

MINIMO = RegraMinimo(tipo="minimo", campo="quantidade", valor=0)
SOMA = RegraSoma(tipo="soma", campo="total", lista="itens", campo_do_item="subtotal")


def pedido(total, *subtotais):
    return {"total": total, "itens": [{"subtotal": valor} for valor in subtotais]}


def test_minimo_aceita_o_proprio_limite():
    assert aplicar(MINIMO, {"quantidade": 0}) == []


def test_minimo_aponta_o_item_da_lista():
    [problema] = aplicar(MINIMO, [{"quantidade": 1}, {"quantidade": -1}])
    assert problema == "item 1: 'quantidade' é -1, abaixo do mínimo 0"


def test_soma_nao_acusa_erro_de_arredondamento():
    assert 0.1 + 0.2 != 0.3
    assert aplicar(SOMA, pedido(0.3, 0.1, 0.2)) == []


def test_soma_detecta_um_centavo_de_diferenca():
    [problema] = aplicar(SOMA, pedido(0.31, 0.1, 0.2))
    assert "'total' é 0.31" in problema
    assert "é 0.3" in problema


@pytest.mark.parametrize(
    "corpo",
    [
        {},
        None,
        "texto",
        [3],
        {"total": "10", "itens": []},
        {"total": True, "itens": []},
        {"total": float("nan"), "itens": []},
        {"total": 10},
        {"total": 10, "itens": [{}]},
        {"total": 10, "itens": [None]},
    ],
)
def test_dados_inesperados_viram_problema_e_nao_excecao(corpo):
    [problema] = aplicar(SOMA, corpo)
    assert "não foi possível conferir a regra" in problema
