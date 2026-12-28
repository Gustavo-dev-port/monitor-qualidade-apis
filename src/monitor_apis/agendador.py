"""Verificações periódicas das APIs cadastradas no banco."""

import os
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from . import alertas, catalogo, historico, verificador
from .cadastro import Cadastro
from .catalogo import ApiCadastrada
from .resultados import Execucao

PAUSA_ENTRE_CICLOS_S = 1
_esperar = time.sleep
PAGINA_DO_DASHBOARD = Path(__file__).parent / "painel" / "app.py"


def verificar_api(banco: Path, api: ApiCadastrada) -> Execucao | None:
    """Roda as verificações ativas, grava o resultado e avisa sobre os alertas.

    Sem nenhuma verificação ativa, não faz nada.
    """
    ativas = [v.dados for v in catalogo.listar_verificacoes(banco, api.id) if v.ativa]
    if not ativas:
        return None
    execucao = verificador.executar(Cadastro(**dict(api.dados), verificacoes=ativas))
    historico.salvar(banco, execucao)
    for alerta in alertas.atualizar(banco, api, datetime.now(UTC)):
        print(alertas.descrever(alerta), flush=True)
    return execucao


def ciclo(banco: Path, agora: float) -> list[Execucao]:
    """Verifica cada API cujo intervalo já passou."""
    execucoes = []
    for api in catalogo.listar_apis(banco):
        if catalogo.reservar(banco, api, agora):
            execucao = verificar_api(banco, api)
            if execucao:
                execucoes.append(execucao)
    return execucoes


def _ciclo_com_aviso(banco: Path) -> None:
    try:
        for execucao in ciclo(banco, time.time()):
            hora = execucao.iniciada_em.astimezone().strftime("%H:%M:%S")
            situacao = f"{execucao.reprovadas} com falha" if execucao.reprovadas else "tudo certo"
            print(f"{hora}  {execucao.api}: {situacao}", flush=True)
    except Exception as erro:
        # Um problema passageiro, como o banco ocupado, não pode encerrar o monitor.
        print(f"Erro ao verificar: {erro}", file=sys.stderr, flush=True)


def rodar(banco: Path, parar: threading.Event) -> None:
    while not parar.is_set():
        _ciclo_com_aviso(banco)
        parar.wait(PAUSA_ENTRE_CICLOS_S)


def rodar_com_dashboard(banco: Path, porta: int) -> int:
    """Abre o Streamlit em outro processo e agenda as verificações enquanto ele rodar."""
    comando = [sys.executable, "-m", "streamlit", "run", str(PAGINA_DO_DASHBOARD)]
    opcoes = {
        # O dashboard não tem login, então só aceita acesso deste computador.
        "server.address": "127.0.0.1",
        "server.port": porta,
        "server.showEmailPrompt": "false",
        "client.toolbarMode": "minimal",
        "browser.gatherUsageStats": "false",
    }
    for nome, valor in opcoes.items():
        comando += [f"--{nome}", str(valor)]
    processo = subprocess.Popen(comando, env=os.environ | {"MONITOR_BANCO": str(banco.resolve())})
    try:
        while processo.poll() is None:
            _ciclo_com_aviso(banco)
            _esperar(PAUSA_ENTRE_CICLOS_S)
        return processo.returncode
    except KeyboardInterrupt:
        print("Dashboard encerrado.")
        return 0
    finally:
        processo.terminate()
        processo.wait()
