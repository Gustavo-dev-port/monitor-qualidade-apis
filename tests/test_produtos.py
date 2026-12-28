import pytest

NOVO = {"nome": "Coxinha", "categoria": "entrada", "preco": 8.5, "quantidade_inicial": 10}


def test_saude(cliente):
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_lista_os_produtos_iniciais(cliente):
    resposta = cliente.get("/produtos")
    assert resposta.status_code == 200
    assert len(resposta.json()) == 5
    assert resposta.json()[0] == {
        "id": 1,
        "nome": "Feijoada",
        "categoria": "prato",
        "preco": 42.9,
    }


def test_produto_inexistente_responde_404(cliente):
    assert cliente.get("/produtos/999").status_code == 404


def test_cadastra_produto_com_estoque(cliente):
    resposta = cliente.post("/produtos", json=NOVO)
    assert resposta.status_code == 201
    produto = resposta.json()
    assert cliente.get(f"/produtos/{produto['id']}").json() == produto
    assert cliente.get(f"/estoque/{produto['id']}").json()["quantidade"] == 10


def test_nome_repetido_responde_409(cliente):
    cliente.post("/produtos", json=NOVO)
    assert cliente.post("/produtos", json=NOVO).status_code == 409
    assert len(cliente.get("/produtos").json()) == 6


@pytest.mark.parametrize("preco", [0.01, 0.07, 1.1, 19.99, 29.9, 1234.56, 10_000])
def test_preco_valido_e_devolvido_sem_alteracao(cliente, preco):
    resposta = cliente.post("/produtos", json=NOVO | {"preco": preco})
    assert resposta.status_code == 201
    assert resposta.json()["preco"] == preco


@pytest.mark.parametrize(
    "alteracao",
    [
        {"preco": 0},
        {"preco": -1},
        {"preco": 1.999},
        {"preco": "caro"},
        {"nome": "   "},
        {"categoria": "brinquedo"},
        {"quantidade_inicial": -1},
    ],
)
def test_dados_invalidos_respondem_422(cliente, alteracao):
    assert cliente.post("/produtos", json=NOVO | alteracao).status_code == 422


@pytest.mark.parametrize("produto_id", ["abc", "0", "-1", str(2**63)])
def test_id_invalido_responde_422(cliente, produto_id):
    assert cliente.get(f"/produtos/{produto_id}").status_code == 422


def test_dados_continuam_ao_reiniciar_a_api(criar_cliente):
    criar_cliente().post("/produtos", json=NOVO)
    assert len(criar_cliente().get("/produtos").json()) == 6
