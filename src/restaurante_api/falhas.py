"""Falhas controladas, para o monitor ter o que detectar.

As falhas alteram só a resposta enviada, nunca o banco. Por isso, desligar uma
falha devolve a API ao estado saudável. As rotas de negócio não sabem que este
módulo existe: tudo acontece em um middleware.
"""

import asyncio
import json
from collections.abc import Callable
from enum import StrEnum
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

ENDERECOS_LOCAIS = {"127.0.0.1", "::1"}


class Falha(StrEnum):
    ERRO_500 = "erro_500"
    LENTIDAO = "lentidao"
    CAMPO_AUSENTE = "campo_ausente"
    TIPO_ERRADO = "tipo_errado"
    TOTAL_INCORRETO = "total_incorreto"
    ESTOQUE_NEGATIVO = "estoque_negativo"


def _sem_preco(produto: dict[str, Any]) -> None:
    produto.pop("preco", None)


def _preco_como_texto(produto: dict[str, Any]) -> None:
    if "preco" in produto:
        produto["preco"] = f"R$ {produto['preco']:.2f}"


def _total_errado(pedido: dict[str, Any]) -> None:
    pedido["total"] = round(pedido["total"] + 10, 2)


def _quantidade_negativa(estoque: dict[str, Any]) -> None:
    estoque["quantidade"] = -1


# Cada falha de conteúdo afeta um recurso e altera cada objeto da resposta.
ALTERACOES: dict[Falha, tuple[str, Callable[[dict[str, Any]], None]]] = {
    Falha.CAMPO_AUSENTE: ("produtos", _sem_preco),
    Falha.TIPO_ERRADO: ("produtos", _preco_como_texto),
    Falha.TOTAL_INCORRETO: ("pedidos", _total_errado),
    Falha.ESTOQUE_NEGATIVO: ("estoque", _quantidade_negativa),
}


class EstadoFalha(BaseModel):
    falha: Falha
    ativa: bool


class MudancaFalha(BaseModel):
    ativa: bool


def _somente_local(request: Request) -> None:
    if request.client is None or request.client.host not in ENDERECOS_LOCAIS:
        raise HTTPException(403, "O modo de falha só aceita acesso local")


router = APIRouter(prefix="/falhas", tags=["falhas"], dependencies=[Depends(_somente_local)])


def _estados(ativas: set[Falha]) -> list[EstadoFalha]:
    return [EstadoFalha(falha=falha, ativa=falha in ativas) for falha in Falha]


@router.get("", summary="Lista as falhas e o estado de cada uma")
def listar(request: Request) -> list[EstadoFalha]:
    return _estados(request.app.state.falhas_ativas)


@router.put("/{falha}", summary="Liga ou desliga uma falha")
def mudar(falha: Falha, mudanca: MudancaFalha, request: Request) -> EstadoFalha:
    ativas: set[Falha] = request.app.state.falhas_ativas
    if mudanca.ativa:
        ativas.add(falha)
    else:
        ativas.discard(falha)
    return EstadoFalha(falha=falha, ativa=mudanca.ativa)


@router.delete("", summary="Desliga todas as falhas")
def desligar_todas(request: Request) -> list[EstadoFalha]:
    request.app.state.falhas_ativas.clear()
    return _estados(request.app.state.falhas_ativas)


def instalar(app: FastAPI, atraso_s: float) -> None:
    ativas: set[Falha] = set()
    app.state.falhas_ativas = ativas
    app.include_router(router)

    @app.middleware("http")
    async def aplicar_falhas(request: Request, call_next) -> Response:
        recurso = request.url.path.strip("/").split("/")[0]
        if request.method != "GET" or recurso not in {"produtos", "estoque", "pedidos"}:
            return await call_next(request)

        if Falha.ERRO_500 in ativas and recurso == "produtos":
            return JSONResponse({"detail": "Erro interno simulado"}, status_code=500)
        if Falha.LENTIDAO in ativas and recurso == "estoque":
            await asyncio.sleep(atraso_s)

        resposta = await call_next(request)
        alteracoes = [
            alterar
            for falha, (alvo, alterar) in ALTERACOES.items()
            if falha in ativas and alvo == recurso
        ]
        if not alteracoes or resposta.status_code != 200:
            return resposta

        corpo = json.loads(b"".join([parte async for parte in resposta.body_iterator]))
        for objeto in corpo if isinstance(corpo, list) else [corpo]:
            for alterar in alteracoes:
                alterar(objeto)
        return JSONResponse(corpo)
