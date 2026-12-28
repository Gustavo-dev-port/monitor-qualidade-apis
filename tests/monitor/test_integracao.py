"""O monitor contra a API do restaurante, por uma conexão HTTP de verdade."""

import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from monitor_apis import historico
from monitor_apis.cli import main
from restaurante_api.app import criar_app
from restaurante_api.config import Config
from restaurante_api.falhas import Falha

EXEMPLO = Path(__file__).parents[2] / "exemplos" / "restaurante.yaml"

# Para cada falha plantada: as verificações que devem acusá-la e o tipo esperado.
ESPERADO = {
    Falha.ERRO_500: {("Lista de produtos", "status"), ("Produto inexistente", "status")},
    Falha.LENTIDAO: {("Lista de estoque", "tempo")},
    Falha.CAMPO_AUSENTE: {("Lista de produtos", "estrutura")},
    Falha.TIPO_ERRADO: {("Lista de produtos", "estrutura")},
    Falha.TOTAL_INCORRETO: {("Lista de pedidos", "regra")},
    Falha.ESTOQUE_NEGATIVO: {("Lista de estoque", "regra")},
}


@pytest.fixture(scope="module")
def url_api(tmp_path_factory):
    config = Config(tmp_path_factory.mktemp("api") / "api.db", True, atraso_lentidao_s=0.7)
    servidor = uvicorn.Server(uvicorn.Config(criar_app(config), port=0, log_level="warning"))
    tarefa = threading.Thread(target=servidor.run, daemon=True)
    tarefa.start()
    limite = time.monotonic() + 10
    while not servidor.started:
        assert tarefa.is_alive() and time.monotonic() < limite, "a API não iniciou"
        time.sleep(0.01)
    porta = servidor.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{porta}"
    servidor.should_exit = True
    tarefa.join(timeout=10)


@pytest.fixture
def monitorar(url_api, tmp_path):
    """Roda o comando e devolve o código de saída e a execução gravada."""
    httpx.delete(f"{url_api}/falhas").raise_for_status()
    texto = EXEMPLO.read_text(encoding="utf-8")
    assert "http://127.0.0.1:8000" in texto
    arquivo = tmp_path / "cadastro.yaml"
    arquivo.write_text(texto.replace("http://127.0.0.1:8000", url_api), encoding="utf-8")
    banco = tmp_path / "monitor.db"

    def _monitorar():
        destino = tmp_path / "saida" / "relatorio.html"
        codigo = main(
            ["verificar", str(arquivo), "--banco", str(banco), "--relatorio", str(destino)]
        )
        assert destino.exists()
        return codigo, historico.carregar(banco, historico.listar(banco)[0].id)

    return _monitorar


def test_api_saudavel_nao_gera_falhas(monitorar):
    codigo, execucao = monitorar()
    assert codigo == 0
    assert [r.falhas for r in execucao.resultados] == [[]] * 6


@pytest.mark.parametrize("falha", list(Falha))
def test_detecta_cada_falha_plantada_e_so_ela(url_api, monitorar, falha):
    httpx.put(f"{url_api}/falhas/{falha}", json={"ativa": True}).raise_for_status()
    codigo, execucao = monitorar()
    assert codigo == 1
    encontradas = {(r.nome, f.tipo.value) for r in execucao.resultados for f in r.falhas}
    assert encontradas == ESPERADO[falha]


def test_verificar_nao_altera_os_dados_da_api(url_api, monitorar):
    rotas = ["/produtos", "/estoque", "/pedidos"]
    antes = [httpx.get(url_api + rota).json() for rota in rotas]
    monitorar()
    assert [httpx.get(url_api + rota).json() for rota in rotas] == antes
