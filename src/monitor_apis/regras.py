"""Regras de negócio aplicadas ao JSON da resposta."""

from decimal import Decimal
from typing import Any

from .cadastro import Regra, RegraMinimo


def _numero(objeto: Any, campo: str) -> Decimal:
    valor = objeto.get(campo) if isinstance(objeto, dict) else None
    # Em Python, True e False também são inteiros; aqui eles não valem como número.
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ValueError(f"o campo '{campo}' não é um número")
    # Passar por texto preserva 0.1 como 0.1, sem o erro de arredondamento do float.
    numero = Decimal(str(valor))
    if not numero.is_finite():
        raise ValueError(f"o campo '{campo}' não é um número")
    return numero


def _conferir(regra: Regra, objeto: Any) -> str | None:
    valor = _numero(objeto, regra.campo)
    if isinstance(regra, RegraMinimo):
        if valor < Decimal(str(regra.valor)):
            return f"'{regra.campo}' é {valor}, abaixo do mínimo {regra.valor:g}"
        return None

    itens = objeto.get(regra.lista)
    if not isinstance(itens, list):
        raise ValueError(f"o campo '{regra.lista}' não é uma lista")
    soma = sum((_numero(item, regra.campo_do_item) for item in itens), Decimal(0))
    if valor != soma:
        return (
            f"'{regra.campo}' é {valor}, mas a soma de "
            f"'{regra.lista}.{regra.campo_do_item}' é {soma}"
        )
    return None


def aplicar(regra: Regra, corpo: Any) -> list[str]:
    """Devolve os problemas encontrados. Em uma lista, confere cada objeto."""
    em_lista = isinstance(corpo, list)
    problemas = []
    for indice, objeto in enumerate(corpo if em_lista else [corpo]):
        try:
            problema = _conferir(regra, objeto)
        except ValueError as erro:
            problema = f"não foi possível conferir a regra: {erro}"
        if problema:
            problemas.append(f"item {indice}: {problema}" if em_lista else problema)
    return problemas
