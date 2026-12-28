"""Indicadores de saúde calculados a partir do histórico."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from .historico import Medicao
from .resultados import TipoFalha

INDISPONIVEL = {TipoFalha.DISPONIBILIDADE, TipoFalha.STATUS}


@dataclass(frozen=True)
class Indicadores:
    total: int
    disponibilidade: float  # de 0 a 1: respondeu, e com o código HTTP esperado
    sem_falhas: float  # de 0 a 1: passou em tudo
    mediana_ms: float | None  # None quando nenhuma verificação teve resposta
    p95_ms: float | None


def percentil(valores: Sequence[float], fracao: float) -> float:
    """O menor valor que cobre a fração pedida das medições (nearest-rank)."""
    ordenados = sorted(valores)
    return ordenados[max(math.ceil(fracao * len(ordenados)), 1) - 1]


def calcular(medicoes: Sequence[Medicao]) -> Indicadores:
    if not medicoes:
        raise ValueError("é preciso ter ao menos uma medição")
    total = len(medicoes)
    disponiveis = sum(not any(f.tipo in INDISPONIVEL for f in m.falhas) for m in medicoes)
    tempos = [m.tempo_ms for m in medicoes if m.status_http is not None]
    return Indicadores(
        total=total,
        disponibilidade=disponiveis / total,
        sem_falhas=sum(not m.falhas for m in medicoes) / total,
        mediana_ms=median(tempos) if tempos else None,
        p95_ms=percentil(tempos, 0.95) if tempos else None,
    )


def por_verificacao(medicoes: Sequence[Medicao]) -> dict[str, list[Medicao]]:
    grupos: dict[str, list[Medicao]] = {}
    for medicao in medicoes:
        grupos.setdefault(medicao.nome, []).append(medicao)
    return grupos


def reduzir(medicoes: Sequence[Medicao], maximo: int) -> list[Medicao]:
    """Diminui a quantidade de pontos de um gráfico sem esconder os problemas.

    Divide as medições em grupos seguidos e fica com a pior de cada um: a que
    falhou ou, se nenhuma falhou, a mais lenta.
    """
    tamanho = max(math.ceil(len(medicoes) / maximo), 1)
    grupos = (medicoes[i : i + tamanho] for i in range(0, len(medicoes), tamanho))
    return [max(grupo, key=lambda m: (bool(m.falhas), m.tempo_ms)) for grupo in grupos]
