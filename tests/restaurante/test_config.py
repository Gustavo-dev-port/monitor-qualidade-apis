from pathlib import Path

from restaurante_api.config import Config


def test_modo_falha_vem_desligado(monkeypatch):
    monkeypatch.delenv("RESTAURANTE_MODO_FALHA", raising=False)
    assert Config.do_ambiente().modo_falha is False


def test_le_variaveis_de_ambiente(monkeypatch):
    monkeypatch.setenv("RESTAURANTE_BANCO", "outro.db")
    monkeypatch.setenv("RESTAURANTE_MODO_FALHA", "1")
    monkeypatch.setenv("RESTAURANTE_ATRASO_S", "0.5")
    assert Config.do_ambiente() == Config(Path("outro.db"), True, 0.5)
