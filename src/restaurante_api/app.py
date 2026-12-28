"""Montagem da aplicação."""

from fastapi import FastAPI

from . import banco, falhas
from .config import Config
from .rotas import estoque, pedidos, produtos


def criar_app(config: Config | None = None) -> FastAPI:
    config = config or Config.do_ambiente()
    banco.inicializar(config.caminho_banco)

    app = FastAPI(
        title="API do Restaurante",
        version="0.1.0",
        description="API fictícia para demonstrar o monitor de qualidade de APIs.",
    )
    app.state.config = config

    @app.get("/saude", tags=["saude"], summary="Informa se a API está no ar")
    def saude() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(produtos.router)
    app.include_router(estoque.router)
    app.include_router(pedidos.router)
    if config.modo_falha:
        falhas.instalar(app, config.atraso_lentidao_s)
    return app
