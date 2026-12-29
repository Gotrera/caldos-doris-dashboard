
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import unicodedata

import pandas as pd
import plotly.express as px
import streamlit as st

from autenticacion import obtener_token
from onedrive import consolidar_encuestas
from analisis import buscar_columna, resumen_nps, ranking_mozos

st.set_page_config(
    page_title="Caldos Doris | Inteligencia Comercial",
    page_icon="🍲",
    layout="wide",
)

MARRON = "#35190F"
CHOCOLATE = "#512918"
TERRACOTA = "#C76A3B"
CREMA = "#FBF5EA"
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

st.markdown("""
<style>
.stApp {background-color:#FBF5EA;color:#35190F;}
h1,h2,h3 {color:#35190F!important;font-family:Georgia,serif;}
section[data-testid="stSidebar"] {background:#F1E4D2;}
div[data-testid="stMetric"] {
    background:white;border-top:4px solid #C76A3B;
    padding:16px;border-radius:12px;
}
div[data-testid="stMetricValue"] {color:#35190F;}
</style>
""", unsafe_allow_html=True)


def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor))
    return "".join(
        c for c in texto if not unicodedata.combining(c)
    ).strip().lower()


def nps_atributo(serie):
    respuestas = serie.dropna().map(normalizar)
    validas = respuestas[
        respuestas.isin(
            ["muy bueno", "bueno", "regular", "malo", "muy malo"]
        )
    ]
    if validas.empty:
        return None
    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(["malo", "muy malo"]).sum()
    return round(100 * (promotores - detractores) / len(validas), 1)


def estado_nps(valor):
    if valor < 60:
        return "Rojo"
    if valor < 80:
        return "Amarillo"
    return "Verde"


def clasificar_comentario(valor):
    texto = normalizar(valor)
    if texto in ("", "nan", "none"):
        return None

    reglas = [
        ("Queja", "Demora", ["demora", "demoro", "tardaron", "espera"]),
        ("Queja", "Atención", ["mala atencion", "mal servicio", "descortes"]),
        ("Queja", "Comida", ["frio", "sin sabor", "insipido", "salado"]),
        ("Queja", "Limpieza", ["sucio", "sucia", "falta de limpieza"]),
        ("Queja", "Precio", ["muy caro", "precio elevado"]),
        ("Sugerencia", "Mejora", ["deberian", "sugiero", "podrian mejorar"]),
        ("Felicitación", "Experiencia positiva",
         ["excelente", "delicioso", "muy rico",
          "buena atencion", "buen servicio", "recomendado"]),
    ]
    for tipo, insight, palabras in reglas:
        if any(p in texto for p in palabras):
            return tipo + " | " + insight
    return "Otro | Por revisar"


@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)


st.caption("CALDOS DORIS  /  INTELIGENCIA COMERCIAL")
st.title("La experiencia que nos distingue.")
st.write("Resumen ejecutivo de satisfacción y participación")

try:
    base, estado_archivos = cargar_encuestas()
except Exception:
    st.error(
        "No fue posible consultar OneDrive. "
        "Revisa la autorización de Microsoft."
    )
    st.stop()

if base.empty:
    st.warning("OneDrive no devolvió respuestas.")
    st.stop()

base = base.copy()
col_fecha = buscar_columna(base, "hora de finalizacion")
if col_fecha is None:
    st.error("No se encontró la columna de fecha de finalización.")
    st.stop()

base["_fecha"] = pd.to_datetime(
    base[col_fecha], errors="coerce", dayfirst=True
).dt.date

hoy = datetime.now(ZoneInfo("America/Lima")).date()
inicio_semana = hoy - timedelta(days=6)
inicio_anterior = hoy - timedelta(days=13)
fin_anterior = hoy - timedelta(days=7)

# Conservar los cuatro locales antes de aplicar filtros.
global_diario = (
    base.dropna(subset=["_fecha"])
    .groupby(["_fecha", "Local"])
    .size()
    .reset_index(name="Encuestas")
)

local = st.sidebar.selectbox(
    "Local", ["Todos los locales"] + LOCALES
)

vista = base.copy()
if local != "Todos los locales":
    vista = vista[vista["Local"] == local]

fechas_validas = vista["_fecha"].dropna()
if not fechas_validas.empty:
    desde = st.sidebar.date_input(
        "Desde", value=fechas_validas.min()
    )
    hasta = st.sidebar.date_input(
        "Hasta", value=fechas_validas.max()
    )
    if desde > hasta:
        st.error("La fecha inicial no puede superar la final.")
        st.stop()
    vista = vista[vista["_fecha"].between(desde, hasta)]

nps = resumen_nps(vista) if not vista.empty else None

hoy_df = global_diario[global_diario["_fecha"] == hoy]
semana_df = global_diario[
    global_diario["_fecha"].between(inicio_semana, hoy)
]
anterior_df = global_diario[
    global_diario["_fecha"].between(inicio_anterior, fin_anterior)
]

hoy_total = int(hoy_df["Encuestas"].sum())
semana_total = int(semana_df["Encuestas"].sum())
anterior_total = int(anterior_df["Encuestas"].sum())
variacion = semana_total - anterior_total

st.markdown("## Resumen ejecutivo")
c1, c2, c3, c4 = st.columns(4)
c1.metric("NPS general" if local == "Todos los locales" else "NPS local",
          f"{nps:+.1f}" if nps is not None else "Sin datos")
c2.metric("Encuestas hoy", hoy_total)
c3.metric("Últimos 7 días", semana_total,
          delta=f"{variacion:+d} vs. 7 días anteriores")
c4.metric("Locales", 4)

st.markdown("### Participación de hoy por local")
cols = st.columns(4)
for i, codigo in enumerate(LOCALES):
    cantidad = int(
        hoy_df.loc[hoy_df["Local"] == codigo, "Encuestas"].sum()
    )
    cols[i].metric(codigo, cantidad)

st.markdown("### Últimos 7 días por local")
resumen = []
for codigo in LOCALES:
    actual = int(
        semana_df.loc[semana_df["Local"] == codigo, "Encuestas"].sum()
    )
    previo = int(
        anterior_df.loc[anterior_df["Local"] == codigo, "Encuestas"].sum()
    )
    resumen.append({
        "Local": codigo,
        "Semana actual": actual,
        "Semana anterior": previo,
        "Variación": actual - previo,
    })

semanal = pd.DataFrame(resumen)
fig_semana = px.bar(
    semanal,
    x="Local",
    y=["Semana actual", "Semana anterior"],
    barmode="group",
    text_auto=True,
    color_discrete_sequence=[TERRACOTA, CHOCOLATE],
)
fig_semana.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    yaxis_title="Encuestas",
    legend_title_text="Período",
)
st.plotly_chart(fig_semana, use_container_width=True)

st.markdown("### Lectura estratégica")
mayor = semanal.loc[semanal["Semana actual"].idxmax()]
menor = semanal.loc[semanal["Semana actual"].idxmin()]
caidas = semanal[semanal["Variación"] < 0]

st.write(
    f"**Mayor participación semanal:** {mayor['Local']} "
    f"({mayor['Semana actual']} encuestas)."
)
st.write(
    f"**Menor participación semanal:** {menor['Local']} "
    f"({menor['Semana actual']} encuestas)."
)
if not caidas.empty:
    st.warning(
        "Locales con caída frente a los 7 días anteriores: "
        + ", ".join(caidas["Local"].tolist())
    )
else:
    st.success("Ningún local presenta caída semanal en cantidad de respuestas.")

st.divider()
st.markdown("## NPS adaptado por atributo")
st.caption(
    "Muy bueno = promotor; Bueno y Regular = pasivos; "
    "Malo y Muy malo = detractores. Escala de -100 a +100."
)

filas = []
for nombre, busqueda in ATRIBUTOS.items():
    columna = buscar_columna(vista, busqueda)
    if columna is not None:
        valor = nps_atributo(vista[columna])
        if valor is not None:
            filas.append({
                "Atributo": nombre,
                "NPS": valor,
                "Estado": estado_nps(valor),
            })

atributos = pd.DataFrame(filas)
if not atributos.empty:
    fig_attr = px.bar(
        atributos.sort_values("NPS"),
        x="NPS", y="Atributo", color="Estado",
        orientation="h", text="NPS",
        range_x=[-105, 105],
        color_discrete_map={
            "Rojo": "#DC2626",
            "Amarillo": "#EAB308",
            "Verde": "#16A34A",
        },
    )
    fig_attr.update_traces(texttemplate="%{text:.1f}")
    fig_attr.update_layout(
        paper_bgcolor=CREMA, plot_bgcolor=CREMA,
        yaxis_title="", xaxis_title="NPS adaptado",
    )
    st.plotly_chart(fig_attr, use_container_width=True)

st.divider()
st.markdown("## Voz del cliente · Insights")

col_comentario = buscar_columna(
    vista, "principal razon de la calificacion"
)
if col_comentario is not None:
    clasificados = (
        vista[col_comentario].map(clasificar_comentario).dropna()
    )
    if not clasificados.empty:
        conteos = (
            clasificados.value_counts()
            .rename_axis("Categoría")
            .reset_index(name="Comentarios")
        )
        st.dataframe(conteos, hide_index=True)
        fig_insights = px.bar(
            conteos,
            x="Comentarios", y="Categoría",
            orientation="h", text="Comentarios",
            color_discrete_sequence=[CHOCOLATE],
        )
        st.plotly_chart(fig_insights, use_container_width=True)
    else:
        st.info("No hay comentarios clasificables.")
else:
    st.info("No se encontró la columna de comentarios.")

st.divider()
st.markdown("## Ranking de mozos")
mozos = ranking_mozos(vista)
if not mozos.empty:
    st.dataframe(mozos, hide_index=True)
else:
    st.info("No hay registros válidos de mozos.")

st.divider()
st.markdown("## Anexo · Evolución diaria por local")
st.caption("Cantidad exacta de respuestas por fecha y local.")

if not global_diario.empty:
    fig_diario = px.bar(
        global_diario,
        x="_fecha", y="Encuestas", color="Local",
        barmode="group", text="Encuestas",
        category_orders={"Local": LOCALES},
    )
    fig_diario.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="Fecha",
        yaxis_title="Encuestas",
    )
    st.plotly_chart(fig_diario, use_container_width=True)
    st.dataframe(
        global_diario.rename(columns={"_fecha": "Fecha"}),
        hide_index=True,
    )

st.divider()
st.caption(
    "CALDOS DORIS | Dashboard ejecutivo estratégico | "
    "Fuente: OneDrive personal"
)
