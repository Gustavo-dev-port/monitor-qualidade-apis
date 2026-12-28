from pathlib import Path

import pytest

from monitor_apis.cadastro import ErroCadastro, carregar

EXEMPLO = Path(__file__).parents[2] / "exemplos" / "restaurante.yaml"

BASE = """
nome: API
url_base: http://127.0.0.1:8000
verificacoes:
  - nome: Início
    rota: /inicio
"""


@pytest.fixture
def escrever(tmp_path):
    def _escrever(texto):
        caminho = tmp_path / "cadastro.yaml"
        caminho.write_text(texto, encoding="utf-8")
        return caminho

    return _escrever


def test_exemplo_do_repositorio_e_valido():
    assert len(carregar(EXEMPLO).verificacoes) == 6


def test_valores_padrao(escrever):
    [verificacao] = carregar(escrever(BASE)).verificacoes
    assert verificacao.nome == "Início"
    assert verificacao.metodo == "GET"
    assert verificacao.status_esperado == 200
    assert verificacao.tempo_maximo_ms is None


@pytest.mark.parametrize(
    ("trecho", "mensagem"),
    [
        ("    tempo_maximo: 500", "tempo_maximo"),
        ("    metodo: BUSCAR", "metodo"),
        ("    status_esperado: 42", "status_esperado"),
        ("    estrutura: { type: numero }", "JSON Schema inválido"),
        ("    regras: [{ tipo: maximo, campo: x, valor: 1 }]", "maximo"),
        ("  - { nome: Início, rota: /outra }", "repetidos: Início"),
        ("  - { nome: Outra, rota: sem-barra }", "rota"),
    ],
)
def test_erros_dizem_onde_esta_o_problema(escrever, trecho, mensagem):
    with pytest.raises(ErroCadastro, match=mensagem):
        carregar(escrever(BASE + trecho))


@pytest.mark.parametrize("texto", ["", "nome: [", "- lista", "nome: API"])
def test_arquivo_malformado(escrever, texto):
    with pytest.raises(ErroCadastro):
        carregar(escrever(texto))


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(ErroCadastro, match="Não foi possível ler"):
        carregar(tmp_path / "nada.yaml")
