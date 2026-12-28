import socket
import sqlite3
import threading
import time

import httpx
import pytest

from monitor_apis import agendador, catalogo, historico


def test_respeita_o_intervalo(banco, api):
    assert len(agendador.ciclo(banco, agora=1000)) == 1
    assert agendador.ciclo(banco, agora=1059) == []
    assert len(agendador.ciclo(banco, agora=1060)) == 1
    assert len(historico.listar(banco)) == 2


def test_mudar_o_intervalo_vale_no_proximo_ciclo(banco, api):
    agendador.ciclo(banco, agora=1000)
    catalogo.salvar_api(banco, api.dados.model_copy(update={"intervalo_s": 5}), api.id)
    assert len(agendador.ciclo(banco, agora=1005)) == 1


def test_dois_processos_nao_repetem_a_verificacao(banco, api):
    assert catalogo.reservar(banco, api, 1000)
    assert not catalogo.reservar(banco, api, 1000)


def test_relogio_atrasado_nao_trava_o_agendamento(banco, api):
    agendador.ciclo(banco, agora=1000)
    assert len(agendador.ciclo(banco, agora=500)) == 1


def test_pausadas_nao_sao_verificadas(banco, api):
    um, dois = catalogo.listar_verificacoes(banco, api.id)
    catalogo.definir_ativa(banco, um.id, False)
    [execucao] = agendador.ciclo(banco, agora=1000)
    assert [r.nome for r in execucao.resultados] == ["Dois"]
    catalogo.definir_ativa(banco, dois.id, False)
    assert agendador.ciclo(banco, agora=2000) == []


def test_erro_em_um_ciclo_nao_encerra_o_agendamento(banco, monkeypatch, capsys):
    parar = threading.Event()
    chamadas = []

    def ciclo(*_):
        chamadas.append(1)
        if len(chamadas) == 1:
            raise sqlite3.OperationalError("database is locked")
        parar.set()
        return []

    monkeypatch.setattr(agendador, "ciclo", ciclo)
    monkeypatch.setattr(agendador, "PAUSA_ENTRE_CICLOS_S", 0)
    agendador.rodar(banco, parar)
    assert len(chamadas) == 2
    assert "database is locked" in capsys.readouterr().err


def test_dashboard_abre_agenda_e_encerra(banco, api, monkeypatch, capsys):
    with socket.socket() as livre:
        livre.bind(("127.0.0.1", 0))
        porta = livre.getsockname()[1]
    url = f"http://127.0.0.1:{porta}/_stcore/health"
    limite = time.monotonic() + 60

    def ctrl_c_quando_estiver_no_ar(_):
        try:
            no_ar = httpx.get(url).status_code == 200
        except httpx.TransportError:
            no_ar = False
        if no_ar:
            raise KeyboardInterrupt
        assert time.monotonic() < limite, "o dashboard não abriu"
        threading.Event().wait(0.1)

    monkeypatch.setenv("STREAMLIT_SERVER_HEADLESS", "true")
    monkeypatch.setattr(agendador, "_esperar", ctrl_c_quando_estiver_no_ar)
    assert agendador.rodar_com_dashboard(banco, porta) == 0
    assert len(historico.listar(banco)) >= 1
    with pytest.raises(httpx.TransportError):
        httpx.get(url)
