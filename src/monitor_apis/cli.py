"""Comandos de terminal do monitor."""

import argparse
import sqlite3
import sys
import threading
from pathlib import Path

from . import agendador, cadastro, catalogo, historico, relatorio, verificador
from .resultados import Execucao

SUCESSO = 0
HOUVE_FALHA = 1
ERRO_DE_USO = 2


def _mostrar(execucao: Execucao) -> None:
    print(f"\n{execucao.api}\n")
    for resultado in execucao.resultados:
        situacao = "OK   " if resultado.passou else "FALHA"
        print(f"{situacao}  {resultado.nome} ({resultado.tempo_ms:.0f} ms)")
        for falha in resultado.falhas:
            print(f"       {falha.tipo}: {falha.mensagem}")
    print(f"\nAprovadas: {execucao.aprovadas} de {execucao.total}")


def _verificar(opcoes: argparse.Namespace) -> int:
    execucao = verificador.executar(cadastro.carregar(opcoes.cadastro))
    _mostrar(execucao)
    execucao_id = historico.salvar(opcoes.banco, execucao)
    relatorio.salvar(execucao, execucao_id, opcoes.relatorio)
    print(f"Execução {execucao_id} gravada. Relatório: {opcoes.relatorio.resolve()}")
    return HOUVE_FALHA if execucao.reprovadas else SUCESSO


def _historico(opcoes: argparse.Namespace) -> int:
    # Sem esta conferência, o SQLite criaria um banco vazio.
    resumos = historico.listar(opcoes.banco, opcoes.limite) if opcoes.banco.exists() else []
    if not resumos:
        print("Nenhuma execução gravada.")
    for resumo in resumos:
        data = resumo.iniciada_em.astimezone().strftime("%d/%m/%Y %H:%M:%S")
        situacao = f"{resumo.reprovadas} com falha" if resumo.reprovadas else "tudo certo"
        print(f"{resumo.id:>4}  {data}  {resumo.api}: {situacao} (total: {resumo.total})")
    return SUCESSO


def _importar(opcoes: argparse.Namespace) -> int:
    dados = cadastro.carregar(opcoes.cadastro)
    catalogo.importar(opcoes.banco, dados)
    print(f"{dados.nome}: {len(dados.verificacoes)} verificações importadas.")
    return SUCESSO


def _agendar(opcoes: argparse.Namespace) -> int:
    print("Verificando as APIs cadastradas. Pressione Ctrl+C para parar.", flush=True)
    try:
        agendador.rodar(opcoes.banco, threading.Event())
    except KeyboardInterrupt:
        print("Agendamento encerrado.")
    return SUCESSO


def _dashboard(opcoes: argparse.Namespace) -> int:
    print("Abrindo o dashboard. Pressione Ctrl+C para parar.", flush=True)
    return agendador.rodar_com_dashboard(opcoes.banco, opcoes.porta)


def _inteiro_positivo(texto: str) -> int:
    valor = int(texto)
    if valor < 1:
        raise argparse.ArgumentTypeError("use um número maior que zero")
    return valor


def _criar_leitor() -> argparse.ArgumentParser:
    leitor = argparse.ArgumentParser(prog="monitor-apis", description=__doc__)
    comandos = leitor.add_subparsers(required=True, metavar="comando")

    verificar = comandos.add_parser("verificar", help="verifica a API e gera o relatório")
    verificar.add_argument("cadastro", type=Path, help="arquivo YAML com as verificações")
    verificar.add_argument("--relatorio", type=Path, default=Path("relatorio.html"))
    verificar.set_defaults(funcao=_verificar)

    listar = comandos.add_parser("historico", help="lista as últimas execuções")
    listar.add_argument("--limite", type=_inteiro_positivo, default=10)
    listar.set_defaults(funcao=_historico)

    importar = comandos.add_parser("importar", help="copia um cadastro YAML para o banco")
    importar.add_argument("cadastro", type=Path, help="arquivo YAML com as verificações")
    importar.set_defaults(funcao=_importar)

    agendar = comandos.add_parser("agendar", help="verifica as APIs do banco periodicamente")
    agendar.set_defaults(funcao=_agendar)

    dashboard = comandos.add_parser("dashboard", help="abre o dashboard e agenda as verificações")
    dashboard.add_argument("--porta", type=_inteiro_positivo, default=8501)
    dashboard.set_defaults(funcao=_dashboard)

    for comando in (verificar, listar, importar, agendar, dashboard):
        comando.add_argument("--banco", type=Path, default=Path("monitor.db"))
    return leitor


def main(argumentos: list[str] | None = None) -> int:
    # No Windows, o terminal pode não ter um caractere que veio da API.
    sys.stdout.reconfigure(errors="replace")
    opcoes = _criar_leitor().parse_args(argumentos)
    try:
        return opcoes.funcao(opcoes)
    except cadastro.ErroCadastro as erro:
        print(erro, file=sys.stderr)
    except (OSError, sqlite3.Error) as erro:
        print(f"Não foi possível gravar ou ler os resultados: {erro}", file=sys.stderr)
    return ERRO_DE_USO
