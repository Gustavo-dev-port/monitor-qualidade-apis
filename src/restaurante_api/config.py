"""Configuração da API, lida de variáveis de ambiente."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    caminho_banco: Path = Path("restaurante.db")
    modo_falha: bool = False
    atraso_lentidao_s: float = 1.5

    @classmethod
    def do_ambiente(cls) -> "Config":
        return cls(
            caminho_banco=Path(os.getenv("RESTAURANTE_BANCO", "restaurante.db")),
            modo_falha=os.getenv("RESTAURANTE_MODO_FALHA", "0") == "1",
            atraso_lentidao_s=float(os.getenv("RESTAURANTE_ATRASO_S", "1.5")),
        )
