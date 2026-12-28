"""Relatório HTML de uma execução, em um único arquivo."""

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined

from .resultados import Execucao


def _data_local(data: datetime) -> str:
    return data.astimezone().strftime("%d/%m/%Y %H:%M:%S")


# O autoescape impede que um texto vindo da API seja interpretado como HTML.
_ambiente = Environment(
    loader=PackageLoader("monitor_apis", "modelos_html"),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_ambiente.filters["data_local"] = _data_local


def gerar(execucao: Execucao, execucao_id: int) -> str:
    modelo = _ambiente.get_template("relatorio.html")
    return modelo.render(execucao=execucao, execucao_id=execucao_id)


def salvar(execucao: Execucao, execucao_id: int, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(gerar(execucao, execucao_id), encoding="utf-8")
