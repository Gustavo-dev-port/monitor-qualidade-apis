"""Cadastro das verificações, lido de um arquivo YAML."""

from pathlib import Path
from typing import Annotated, Any, Literal, Self

import yaml
from jsonschema import Draft202012Validator, SchemaError
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationError,
    field_validator,
    model_validator,
)


class ErroCadastro(Exception):
    """O arquivo de cadastro não existe ou tem algum problema."""


class _Modelo(BaseModel):
    # Um campo com nome errado vira erro, em vez de ser ignorado em silêncio.
    model_config = ConfigDict(extra="forbid")


class RegraMinimo(_Modelo):
    """O campo numérico não pode ficar abaixo do valor."""

    tipo: Literal["minimo"]
    campo: str
    valor: float


class RegraSoma(_Modelo):
    """O campo deve ser igual à soma de um campo dos itens de uma lista."""

    tipo: Literal["soma"]
    campo: str
    lista: str
    campo_do_item: str


Regra = Annotated[RegraMinimo | RegraSoma, Field(discriminator="tipo")]


class Verificacao(_Modelo):
    nome: str = Field(min_length=1)
    metodo: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    rota: str = Field(pattern="^/")
    corpo: Any = None
    status_esperado: int = Field(default=200, ge=100, le=599)
    tempo_maximo_ms: float | None = Field(default=None, gt=0)
    estrutura: dict[str, Any] | None = None
    regras: list[Regra] = []

    @field_validator("estrutura")
    @classmethod
    def _conferir_estrutura(cls, estrutura: dict[str, Any] | None) -> dict[str, Any] | None:
        if estrutura is not None:
            try:
                Draft202012Validator.check_schema(estrutura)
            except SchemaError as erro:
                raise ValueError(f"JSON Schema inválido: {erro.message}") from erro
        return estrutura


class Api(_Modelo):
    nome: str = Field(min_length=1)
    url_base: HttpUrl
    limite_espera_s: float = Field(default=10, gt=0, le=300)
    intervalo_s: int = Field(default=60, ge=5, le=86_400)
    falhas_para_alertar: int = Field(default=3, ge=1, le=100)


class Cadastro(Api):
    verificacoes: list[Verificacao] = Field(min_length=1)

    @model_validator(mode="after")
    def _conferir_nomes(self) -> Self:
        nomes = [verificacao.nome for verificacao in self.verificacoes]
        repetidos = sorted({nome for nome in nomes if nomes.count(nome) > 1})
        if repetidos:
            raise ValueError(f"nomes de verificação repetidos: {', '.join(repetidos)}")
        return self


def descrever_problemas(erro: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(parte) for parte in problema['loc']) or 'cadastro'}: {problema['msg']}"
        for problema in erro.errors()
    ]


def carregar(caminho: Path) -> Cadastro:
    try:
        dados = yaml.safe_load(caminho.read_text(encoding="utf-8"))
        return Cadastro.model_validate(dados)
    except (OSError, UnicodeDecodeError) as erro:
        raise ErroCadastro(f"Não foi possível ler {caminho}: {erro}") from erro
    except yaml.YAMLError as erro:
        raise ErroCadastro(f"{caminho} não é um YAML válido: {erro}") from erro
    except ValidationError as erro:
        linhas = "\n".join(f"  {linha}" for linha in descrever_problemas(erro))
        raise ErroCadastro(f"{caminho} tem problemas:\n{linhas}") from erro
