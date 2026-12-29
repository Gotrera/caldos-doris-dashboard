
import streamlit as st
import pandas as pd
import plotly.express as px
import unicodedata

from autenticacion import obtener_token
from onedrive import consolidar_encuestas
from analisis import (
    buscar_columna,
    resumen_nps,
    ranking_mozos,
    encuestados_por_dia,
    resumen_comentarios,
)

st.set_page_config(
    page_title="Caldos Doris | Experiencia del Cliente",
    page_icon="🍲",
    layout="wide",
)

MARRON = "#35190F"
CHOCOLATE = "#512918"
TERRACOTA = "#C76A3B"
CREMA = "#FBF5EA"
DORADO = "#D7A16B"

LOCALES = ["L1", "L3", "L4", "L5"]

ATRIBUTOS = {
    "Calidad y sabor": "Calidad y sabor de los platos",
    "Amabilidad": "Amabilidad del personal",
    "Limpieza": "Limpieza del restaurante",
    "Ambiente": "Ambiente del restaurante",
    "Presentación": "Presentación de los platos",
    "Relación calidad-precio": "Relación calidad",
    "Pago y despedida": "Tiempo para pagar y despedida",
    "Rapidez": "Rapidez en la atención",
}

st.markdown(
    """
    <style>
    .stApp {
        background-color: #FBF5EA;
        color: #35190F;
    }
    h1, h2, h3 {
        color: #35190F !important;
        font-family: Georgia, serif;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border-top: 4px solid #C76A3B;
        padding: 18px;
        border-radius: 12px;
    }
    div[data-testid="stMetricValue"] {
        color: #35190F;
    }
    section[data-testid="stSidebar"] {
        background-color: #F1E4D2;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    return "".join(
        c for c in texto if not unicodedata.combining(c)
    ).strip().lower()


def puntuacion_atributo(valores):
    escala = {
        "muy bueno": 100,
        "bueno": 75,
        "regular": 50,
        "malo": 25,
        "muy malo": 0,
    }
    puntuaciones = valores.dropna().map(
        lambda x: escala.get(normalizar(x))
    ).dropna()

    if puntuaciones.empty:
        return None

    return round(float(puntuaciones.mean()), 1)


def tabla_atributos(datos):
    filas = []
    for nombre, busqueda in ATRIBUTOS.items():
        columna = buscar_columna(datos, busqueda)
        if columna is not None:
            valor = puntuacion_atributo(datos[columna])
            if valor is not None:
                filas.append({
                    "Atributo": nombre,
                    "Satisfacción (%)": valor,
                })
    return pd.DataFrame(
        filas, columns=["Atributo", "Satisfacción (%)"]
    )


@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)


st.markdown("# 🍲 CALDOS DORIS")
st.markdown("## La experiencia que nos distingue")
st.caption(
    "Dashboard ejecutivo de satisfacción, servicio y experiencia del cliente"
)

try:
    datos, estado_locales = cargar_encuestas()
except Exception:
    datos = pd.DataFrame()
    estado_locales = {}
    st.warning(
        "No fue posible actualizar los datos desde OneDrive. "
        "Comprueba la autorización de Microsoft."
    )

local = st.sidebar.selectbox(
    "Local",
    ["Todos los locales"] + LOCALES,
)

st.sidebar.markdown("### Período de análisis")

if not datos.empty:
    fecha_col = buscar_columna(datos, "hora de finalizacion")

    if fecha_col is not None:
        datos = datos.copy()
        datos["_fecha"] = pd.to_datetime(
            datos[fecha_col],
            errors="coerce",
            dayfirst=True,
        ).dt.date

        fechas = datos["_fecha"].dropna()

        if not fechas.empty:
            desde = st.sidebar.date_input(
                "Desde", value=fechas.min()
            )
            hasta = st.sidebar.date_input(
                "Hasta", value=fechas.max()
            )
            if desde <= hasta:
                datos = datos[
                    datos["_fecha"].between(desde, hasta)
                ]
            else:
                st.sidebar.error(
                    "La fecha inicial debe ser anterior a la final."
                )

if local != "Todos los locales" and not datos.empty:
    datos = datos[datos["Local"] == local]

if datos.empty:
    st.info(
        "No hay encuestas disponibles para los filtros seleccionados "
        "o la conexión con OneDrive está pendiente."
    )
    st.stop()

nps = resumen_nps(datos)

st.markdown("### Indicadores principales")

c1, c2, c3 = st.columns(3)

c1.metric(
    "NPS de recomendación",
    f"{nps:+.1f}" if nps is not None else "Sin datos",
)
c2.metric("Registros disponibles", len(datos))
c3.metric(
    "Locales con registros",
    datos["Local"].nunique(),
)

st.caption(
    "NPS = porcentaje de promotores (9–10) menos "
    "porcentaje de detractores (0–6)."
)

st.divider()

st.markdown("## Satisfacción por atributo")
st.caption(
    "Nota sobre 100 puntos: Muy bueno 100, Bueno 75, "
    "Regular 50, Malo 25, Muy malo 0."
)

atributos_df = tabla_atributos(datos)

if not atributos_df.empty:
    atributos_df = atributos_df.sort_values(
        "Satisfacción (%)", ascending=True
    )
    fig = px.bar(
        atributos_df,
        x="Satisfacción (%)",
        y="Atributo",
        orientation="h",
        text="Satisfacción (%)",
        range_x=[0, 100],
        color_discrete_sequence=[TERRACOTA],
    )
    fig.update_traces(
        texttemplate="%{text:.1f}%",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="Satisfacción sobre 100",
        yaxis_title="",
        margin=dict(l=20, r=45, t=15, b=30),
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No se encontraron columnas válidas de atributos.")

st.divider()

st.markdown("## Comparativo de locales")

comparativo = []
for codigo in LOCALES:
    grupo = datos[datos["Local"] == codigo]
    if not grupo.empty:
        comparativo.append({
            "Local": codigo,
            "NPS": resumen_nps(grupo),
            "Registros": len(grupo),
        })

if comparativo:
    tabla_locales = pd.DataFrame(comparativo)
    st.dataframe(tabla_locales, hide_index=True)
    validos = tabla_locales.dropna(subset=["NPS"])
    if not validos.empty:
        fig_locales = px.bar(
            validos,
            x="Local",
            y="NPS",
            text="NPS",
            range_y=[-100, 100],
            color_discrete_sequence=[CHOCOLATE],
        )
        fig_locales.update_layout(
            paper_bgcolor=CREMA,
            plot_bgcolor=CREMA,
        )
        st.plotly_chart(fig_locales, use_container_width=True)

st.divider()

st.markdown("## Ranking de mozos")
st.caption("Participación medida por cantidad de encuestas.")

mozos = ranking_mozos(datos)
if not mozos.empty:
    st.dataframe(mozos, hide_index=True)
    fig_mozos = px.bar(
        mozos.head(15).sort_values("Encuestas"),
        x="Encuestas",
        y="Mozo",
        orientation="h",
        color_discrete_sequence=[TERRACOTA],
    )
    st.plotly_chart(fig_mozos, use_container_width=True)
else:
    st.info(
        "No se encontró la columna de mozos o no hay respuestas válidas."
    )

st.divider()

st.markdown("## Insights de comentarios")
st.caption(
    "Clasificación preliminar por palabras clave. "
    "Requiere revisión cualitativa."
)

comentarios = resumen_comentarios(datos)
if not comentarios.empty:
    st.dataframe(comentarios, hide_index=True)
    fig_comentarios = px.bar(
        comentarios,
        x="Comentarios",
        y="Insight",
        orientation="h",
        color_discrete_sequence=[CHOCOLATE],
    )
    st.plotly_chart(fig_comentarios, use_container_width=True)
else:
    st.info("No se encontraron comentarios clasificables.")

st.divider()

st.markdown("## Anexo: encuestados y NPS por día")

diario = encuestados_por_dia(datos)
if not diario.empty:
    diario = diario.sort_values("Fecha")
    st.dataframe(diario, hide_index=True)

    fig_diario = px.line(
        diario,
        x="Fecha",
        y="NPS",
        markers=True,
        color_discrete_sequence=[TERRACOTA],
    )
    fig_diario.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
    )
    st.plotly_chart(fig_diario, use_container_width=True)
else:
    st.info("No se encontraron fechas válidas para el anexo diario.")

st.divider()
st.caption(
    "CALDOS DORIS | Experiencia del cliente | "
    "Datos consultados desde OneDrive"
)
