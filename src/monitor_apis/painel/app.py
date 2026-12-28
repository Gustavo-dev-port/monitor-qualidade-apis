"""Página inicial do dashboard. Para abrir, use o comando `monitor-apis dashboard`."""

import os
from pathlib import Path

import streamlit as st

from monitor_apis import catalogo
from monitor_apis.painel import cadastro, saude

st.set_page_config(
    page_title="Monitor de APIs", page_icon=":material/monitor_heart:", layout="wide"
)
st.title("Monitor de APIs")

banco = Path(os.getenv("MONITOR_BANCO", "monitor.db"))
apis = catalogo.listar_apis(banco)

if aviso := st.session_state.pop("aviso", None):
    st.success(aviso)

saude.mostrar_alertas(banco)

if not apis:
    st.info("Nenhuma API cadastrada. Preencha os dados da primeira.")
    cadastro.formulario_api(banco)
    st.stop()

api = st.selectbox("API", apis, format_func=lambda api: api.dados.nome, key="api")
aba_saude, aba_cadastro = st.tabs(["Saúde", "Cadastro"])
with aba_saude:
    saude.mostrar(banco, api)
with aba_cadastro:
    cadastro.mostrar(banco, api)
