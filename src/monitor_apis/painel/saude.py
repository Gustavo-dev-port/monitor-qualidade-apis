"""Aba com os indicadores, o gráfico de tempo de resposta e as falhas recentes."""

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from monitor_apis import agendador, alertas, historico, indicadores
from monitor_apis.catalogo import ApiCadastrada
from monitor_apis.historico import Medicao

PERIODOS = {
    "Última hora": timedelta(hours=1),
    "24 horas": timedelta(hours=24),
    "7 dias": timedelta(days=7),
}
MAXIMO_DE_FALHAS = 20
MAXIMO_DE_PONTOS = 500

AZUL = "#338ced"
VERMELHO = "#dc3c3d"


def porcentagem(fracao: float) -> str:
    # Arredonda para baixo: 99,97% não pode aparecer como 100%.
    return f"{math.floor(fracao * 1000) / 10:.1f}%".replace(".", ",")


def milissegundos(valor: float | None) -> str:
    return "sem resposta" if valor is None else f"{valor:.0f} ms"


def _hora_local(quando: datetime) -> datetime:
    # Sem fuso, para o navegador mostrar a hora como ela está.
    return quando.astimezone().replace(tzinfo=None)


def _grafico(medicoes: list[Medicao]) -> alt.LayerChart:
    dados = pd.DataFrame(
        {
            "quando": [_hora_local(m.quando) for m in medicoes],
            "tempo": [m.tempo_ms for m in medicoes],
            "respondeu": [m.status_http is not None for m in medicoes],
            "situacao": ["Com falha" if m.falhas else "Sem falha" for m in medicoes],
            "detalhe": [m.falhas[0].mensagem if m.falhas else "" for m in medicoes],
        }
    )
    duracao = medicoes[-1].quando - medicoes[0].quando
    if duracao < timedelta(minutes=10):
        formato = "%H:%M:%S"
    elif duracao <= timedelta(days=1):
        formato = "%H:%M"
    else:
        formato = "%d/%m %H:%M"
    eixo_x = alt.X(
        "quando:T", title=None, axis=alt.Axis(format=formato, labelOverlap=True, tickCount=8)
    )
    eixo_y = alt.Y("tempo:Q", title="Tempo de resposta (ms)", axis=alt.Axis(format="d"))
    linha = (
        alt.Chart(dados[dados["respondeu"]])
        .mark_line(color=AZUL, strokeWidth=2)
        .encode(eixo_x, eixo_y)
    )
    # Pontos invisíveis e largos facilitam passar o mouse sobre a linha.
    pontos = (
        alt.Chart(dados)
        .mark_point(size=90, filled=True)
        .encode(
            eixo_x,
            eixo_y,
            color=alt.Color(
                "situacao:N",
                title=None,
                scale=alt.Scale(domain=["Sem falha", "Com falha"], range=[AZUL, VERMELHO]),
                legend=alt.Legend(orient="top"),
            ),
            shape=alt.Shape(
                "situacao:N",
                title=None,
                scale=alt.Scale(domain=["Sem falha", "Com falha"], range=["circle", "triangle-up"]),
            ),
            opacity=alt.condition(alt.datum.situacao == "Com falha", alt.value(1), alt.value(0.01)),
            tooltip=[
                alt.Tooltip("quando:T", title="Horário", format="%d/%m %H:%M:%S"),
                alt.Tooltip("tempo:Q", title="Tempo (ms)", format=".0f"),
                alt.Tooltip("situacao:N", title="Situação"),
                alt.Tooltip("detalhe:N", title="Falha"),
            ],
        )
    )
    return (linha + pontos).properties(height=300)


def _tabela_de_endpoints(grupos: dict[str, list[Medicao]]) -> pd.DataFrame:
    linhas = []
    for nome, medicoes in grupos.items():
        resumo = indicadores.calcular(medicoes)
        linhas.append(
            {
                "Verificação": nome,
                "Última": "❌ Com falha" if medicoes[-1].falhas else "✅ Sem falha",
                "Disponibilidade": porcentagem(resumo.disponibilidade),
                "Sem falhas": porcentagem(resumo.sem_falhas),
                "Mediana": milissegundos(resumo.mediana_ms),
                "p95": milissegundos(resumo.p95_ms),
                "Medições": resumo.total,
            }
        )
    return pd.DataFrame(linhas)


def _tabela_de_falhas(medicoes: list[Medicao]) -> pd.DataFrame:
    linhas = [
        {
            "Horário": _hora_local(m.quando).strftime("%d/%m/%Y %H:%M:%S"),
            "Verificação": m.nome,
            "Tipo": falha.tipo.value,
            "O que aconteceu": falha.mensagem,
        }
        for m in reversed(medicoes)
        for falha in m.falhas
    ]
    return pd.DataFrame(linhas[:MAXIMO_DE_FALHAS])


def _tabela_de_alertas(lista: list[alertas.Alerta]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Início": _hora_local(alerta.aberto_em).strftime("%d/%m/%Y %H:%M:%S"),
            "Verificação": alerta.verificacao,
            "Situação": "🔴 Aberto" if alerta.duracao is None else "Encerrado",
            "Duração": "" if alerta.duracao is None else alertas.descrever_duracao(alerta.duracao),
            "Motivo": alerta.mensagem,
        }
        for alerta in lista
    )


@st.fragment(run_every="5s")
def mostrar_alertas(banco: Path) -> None:
    """Alertas abertos de todas as APIs, no alto da página."""
    for alerta in alertas.abertos(banco):
        inicio = _hora_local(alerta.aberto_em).strftime("%d/%m às %H:%M")
        # Texto simples: a mensagem vem da API e não pode virar Markdown.
        with st.container(border=True):
            st.badge("Alerta", icon=":material/error:", color="red")
            st.text(f"{alerta.api} / {alerta.verificacao}, desde {inicio}\n{alerta.mensagem}")


@st.fragment(run_every="5s")
def _indicadores(banco: Path, api: ApiCadastrada, periodo: str) -> None:
    desde = datetime.now(UTC) - PERIODOS[periodo]
    medicoes = historico.medicoes(banco, api.dados.nome, desde)
    if not medicoes:
        st.info("Ainda não há medições neste período.")
        return

    resumo = indicadores.calcular(medicoes)
    colunas = st.columns(4)
    colunas[0].metric(
        "Disponibilidade",
        porcentagem(resumo.disponibilidade),
        help="Verificações em que a API respondeu com o código HTTP esperado.",
    )
    colunas[1].metric(
        "Sem falhas",
        porcentagem(resumo.sem_falhas),
        help="Verificações que passaram em tudo: código, tempo, estrutura e regras.",
    )
    colunas[2].metric("Tempo mediano", milissegundos(resumo.mediana_ms))
    colunas[3].metric(
        "Tempo p95",
        milissegundos(resumo.p95_ms),
        help="95% das respostas chegaram em até este tempo.",
    )

    grupos = indicadores.por_verificacao(medicoes)
    st.subheader("Verificações")
    st.dataframe(_tabela_de_endpoints(grupos), hide_index=True, width="stretch")

    st.subheader("Evolução do tempo de resposta")
    nome = st.selectbox("Verificação", list(grupos), key=f"evolucao_{api.id}")
    st.altair_chart(_grafico(indicadores.reduzir(grupos[nome], MAXIMO_DE_PONTOS)), width="stretch")

    st.subheader("Alertas")
    ultimos = alertas.recentes(banco, api.id)
    if ultimos:
        st.dataframe(_tabela_de_alertas(ultimos), hide_index=True, width="stretch")
    else:
        st.write("Nenhum alerta até agora.")

    st.subheader("Falhas recentes")
    falhas = _tabela_de_falhas(medicoes)
    if falhas.empty:
        st.write("Nenhuma falha neste período.")
    else:
        st.dataframe(falhas, hide_index=True, width="stretch")


def mostrar(banco: Path, api: ApiCadastrada) -> None:
    esquerda, direita = st.columns([3, 1], vertical_alignment="bottom")
    periodo = esquerda.radio("Período", list(PERIODOS), horizontal=True, key="periodo")
    if direita.button("Verificar agora", width="stretch"):
        with st.spinner("Verificando..."):
            execucao = agendador.verificar_api(banco, api)
        if execucao is None:
            st.warning("Nenhuma verificação ativa. Inclua ou retome uma na aba Cadastro.")
    _indicadores(banco, api, periodo)
