"""Aba para incluir, editar e pausar APIs e verificações."""

import json
from pathlib import Path
from typing import Any, get_args

import streamlit as st
from pydantic import ValidationError

from monitor_apis import catalogo
from monitor_apis.cadastro import Api, ErroCadastro, Verificacao, descrever_problemas
from monitor_apis.catalogo import ApiCadastrada, VerificacaoCadastrada

METODOS = get_args(Verificacao.model_fields["metodo"].annotation)


def _concluir(aviso: str) -> None:
    """Recarrega a página, que mostra o aviso e os dados novos."""
    st.session_state["aviso"] = aviso
    st.rerun()


def _mostrar_erro(erro: ErroCadastro | ValidationError) -> None:
    problemas = descrever_problemas(erro) if isinstance(erro, ValidationError) else [str(erro)]
    for problema in problemas:
        st.error(problema)


def _para_texto(valor: Any) -> str:
    return "" if valor in (None, []) else json.dumps(valor, ensure_ascii=False, indent=2)


def _ler_json(campo: str, texto: str) -> Any:
    if not texto.strip():
        return None
    try:
        return json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ErroCadastro(f"{campo}: JSON inválido na linha {erro.lineno}") from erro


def formulario_api(banco: Path, api: ApiCadastrada | None = None) -> None:
    atual = api.dados if api else None
    with st.form(f"api_{api.id if api else 'nova'}"):
        nome = st.text_input("Nome da API", atual.nome if atual else "")
        url_base = st.text_input(
            "Endereço base",
            str(atual.url_base) if atual else "",
            placeholder="http://127.0.0.1:8000",
        )
        intervalo = st.number_input(
            "Intervalo entre verificações (s)", 5, 86_400, atual.intervalo_s if atual else 60
        )
        limite = st.number_input(
            "Limite de espera por resposta (s)",
            0.1,
            300.0,
            float(atual.limite_espera_s) if atual else 10.0,
        )
        falhas = st.number_input(
            "Falhas seguidas para abrir um alerta",
            1,
            100,
            atual.falhas_para_alertar if atual else 3,
        )
        if not st.form_submit_button("Salvar API"):
            return
    try:
        dados = Api(
            nome=nome.strip(),
            url_base=url_base.strip(),
            intervalo_s=intervalo,
            limite_espera_s=limite,
            falhas_para_alertar=falhas,
        )
        catalogo.salvar_api(banco, dados, api.id if api else None)
    except (ErroCadastro, ValidationError) as erro:
        _mostrar_erro(erro)
    else:
        _concluir(f"API {dados.nome} salva.")


def _formulario_verificacao(
    banco: Path, api: ApiCadastrada, verificacao: VerificacaoCadastrada | None = None
) -> None:
    atual = verificacao.dados if verificacao else None
    chave = f"verificacao_{verificacao.id}" if verificacao else f"nova_verificacao_{api.id}"
    with st.form(chave):
        nome = st.text_input("Nome da verificação", atual.nome if atual else "")
        esquerda, direita = st.columns([1, 3])
        metodo = esquerda.selectbox("Método", METODOS, METODOS.index(atual.metodo) if atual else 0)
        rota = direita.text_input("Rota", atual.rota if atual else "/")
        esquerda, direita = st.columns(2)
        status = esquerda.number_input(
            "Código HTTP esperado", 100, 599, atual.status_esperado if atual else 200
        )
        tempo = direita.number_input(
            "Tempo máximo (ms)",
            min_value=0.0,
            value=atual.tempo_maximo_ms if atual else None,
            placeholder="sem limite",
        )
        corpo = st.text_area("Corpo a enviar (JSON)", _para_texto(atual.corpo) if atual else "")
        estrutura = st.text_area(
            "Estrutura da resposta (JSON Schema)", _para_texto(atual.estrutura) if atual else ""
        )
        regras = st.text_area(
            "Regras de negócio (lista em JSON)",
            _para_texto([regra.model_dump() for regra in atual.regras]) if atual else "",
            help='Exemplo: [{"tipo": "minimo", "campo": "quantidade", "valor": 0}]',
        )
        if not st.form_submit_button("Salvar verificação"):
            return
    try:
        dados = Verificacao(
            nome=nome.strip(),
            metodo=metodo,
            rota=rota.strip(),
            corpo=_ler_json("Corpo", corpo),
            status_esperado=status,
            tempo_maximo_ms=tempo,
            estrutura=_ler_json("Estrutura", estrutura),
            regras=_ler_json("Regras", regras) or [],
        )
        catalogo.salvar_verificacao(banco, api.id, dados, verificacao.id if verificacao else None)
    except (ErroCadastro, ValidationError) as erro:
        _mostrar_erro(erro)
    else:
        _concluir(f"Verificação {dados.nome} salva.")


def mostrar(banco: Path, api: ApiCadastrada) -> None:
    st.subheader("Verificações")
    for verificacao in catalogo.listar_verificacoes(banco, api.id):
        dados = verificacao.dados
        esquerda, direita = st.columns([5, 1])
        with esquerda.expander(f"{dados.nome}: {dados.metodo} {dados.rota}"):
            _formulario_verificacao(banco, api, verificacao)
        ativa = direita.toggle("Ativa", verificacao.ativa, key=f"ativa_{verificacao.id}")
        if ativa != verificacao.ativa:
            catalogo.definir_ativa(banco, verificacao.id, ativa)
            _concluir(
                f"{dados.nome}: {'verificação retomada' if ativa else 'verificação pausada'}."
            )
    with st.expander("Incluir verificação", icon=":material/add:"):
        _formulario_verificacao(banco, api)

    st.subheader("APIs")
    with st.expander(f"Editar {api.dados.nome}", icon=":material/edit:"):
        formulario_api(banco, api)
    with st.expander("Incluir API", icon=":material/add:"):
        formulario_api(banco)
