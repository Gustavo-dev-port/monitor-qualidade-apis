"""O que uma execução do monitor produz."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from statistics import median


class TipoFalha(StrEnum):
    DISPONIBILIDADE = "disponibilidade"
    STATUS = "status"
    TEMPO = "tempo"
    ESTRUTURA = "estrutura"
    REGRA = "regra"


@dataclass(frozen=True)
class Falha:
    tipo: TipoFalha
    mensagem: str


@dataclass(frozen=True)
class Resultado:
    nome: str
    metodo: str
    url: str
    status_http: int | None  # None quando a API não respondeu
    tempo_ms: float
    falhas: list[Falha] = field(default_factory=list)

    @property
    def passou(self) -> bool:
        return not self.falhas


@dataclass(frozen=True)
class Execucao:
    api: str
    iniciada_em: datetime
    resultados: list[Resultado]

    @property
    def total(self) -> int:
        return len(self.resultados)

    @property
    def aprovadas(self) -> int:
        return sum(resultado.passou for resultado in self.resultados)

    @property
    def reprovadas(self) -> int:
        return self.total - self.aprovadas

    @property
    def tempo_mediano_ms(self) -> float | None:
        """Mediana das verificações que tiveram resposta."""
        tempos = [r.tempo_ms for r in self.resultados if r.status_http is not None]
        return median(tempos) if tempos else None
