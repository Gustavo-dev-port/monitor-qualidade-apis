from pathlib import Path

import pytest

from monitor_apis import catalogo
from monitor_apis.cadastro import Cadastro

EXEMPLO = Path(__file__).parents[2] / "exemplos" / "restaurante.yaml"


@pytest.fixture
def banco(tmp_path):
    return tmp_path / "monitor.db"


@pytest.fixture
def dados():
    """Uma API que recusa conexões: responde rápido e sempre com falha."""
    return Cadastro(
        nome="API",
        url_base="http://127.0.0.1:1",
        intervalo_s=60,
        verificacoes=[{"nome": "Um", "rota": "/um"}, {"nome": "Dois", "rota": "/dois"}],
    )


@pytest.fixture
def api(banco, dados):
    catalogo.importar(banco, dados)
    [api] = catalogo.listar_apis(banco)
    return api
