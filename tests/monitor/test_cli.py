import pytest

from monitor_apis.cli import main

FORA_DO_AR = """
nome: API parada
url_base: http://127.0.0.1:1
verificacoes:
  - { nome: Início, rota: / }
"""


@pytest.fixture(autouse=True)
def pasta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_api_fora_do_ar_fica_no_historico(pasta, capsys):
    (pasta / "api.yaml").write_text(FORA_DO_AR, encoding="utf-8")
    assert main(["verificar", "api.yaml"]) == 1
    assert "Aprovadas: 0 de 1" in capsys.readouterr().out
    assert (pasta / "relatorio.html").exists()

    assert main(["historico"]) == 0
    assert "API parada: 1 com falha (total: 1)" in capsys.readouterr().out


def test_cadastro_com_erro_nao_grava_nada(pasta, capsys):
    assert main(["verificar", "nada.yaml"]) == 2
    assert "Não foi possível ler" in capsys.readouterr().err
    assert list(pasta.iterdir()) == []


def test_historico_vazio_nao_cria_o_banco(pasta, capsys):
    assert main(["historico"]) == 0
    assert "Nenhuma execução gravada" in capsys.readouterr().out
    assert list(pasta.iterdir()) == []


def test_banco_invalido_da_mensagem_clara(pasta, capsys):
    (pasta / "monitor.db").write_text("isto não é um banco SQLite" * 50, encoding="utf-8")
    assert main(["historico"]) == 2
    assert "Não foi possível" in capsys.readouterr().err


@pytest.mark.parametrize("limite", ["0", "-1", "x"])
def test_limite_invalido(limite):
    with pytest.raises(SystemExit) as saida:
        main(["historico", "--limite", limite])
    assert saida.value.code == 2


def test_importar_e_agendar(pasta, capsys, monkeypatch):
    (pasta / "api.yaml").write_text(FORA_DO_AR, encoding="utf-8")
    assert main(["importar", "api.yaml"]) == 0
    assert "API parada: 1 verificações importadas" in capsys.readouterr().out

    def interromper(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("threading.Event.wait", interromper)
    assert main(["agendar"]) == 0
    assert "API parada: 1 com falha" in capsys.readouterr().out
