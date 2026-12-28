from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from restaurante_api.app import criar_app
from restaurante_api.config import Config


@pytest.fixture
def criar_cliente(tmp_path: Path) -> Callable[..., TestClient]:
    """Cria clientes ligados a um banco temporário, exclusivo de cada teste."""

    def _criar(host: str = "127.0.0.1", **opcoes) -> TestClient:
        config = Config(caminho_banco=tmp_path / "teste.db", **opcoes)
        return TestClient(criar_app(config), client=(host, 50000))

    return _criar


@pytest.fixture
def cliente(criar_cliente) -> TestClient:
    return criar_cliente()


@pytest.fixture
def cliente_falhas(criar_cliente) -> TestClient:
    return criar_cliente(modo_falha=True, atraso_lentidao_s=0.2)
