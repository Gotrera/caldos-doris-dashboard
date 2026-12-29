
import streamlit as st
import pandas as pd
import plotly.express as px
from autenticacion import obtener_token
from onedrive import consolidar_encuestas
from analisis import resumen_nps, resumen_atributos, ranking_mozos, encuestados_por_dia

st.set_page_config(
    page_title="Caldos Doris | Dashboard Ejecutivo",
    page_icon="🍲",
    layout="wide"
)

MARRON = "#3B1D05"
NARANJA = "#E9540D"
CREMA = "#FFF4E6"

st.markdown(f"""
<style>
.stApp {{background-color: {CREMA};}}
h1, h2, h3 {{color: {MARRON};}}
div[data-testid="stMetric"] {{
    background: white;
    border-top: 4px solid {NARANJA};
    padding: 18px;
    border-radius: 12px;
}}
</style>
""", unsafe_allow_html=True)

ATRIBUTOS = [
    "Calidad y sabor de los platos",
    "Amabilidad del personal",
    "Limpieza del restaurante",
    "Ambiente del restaurante",
    "Presentación de los platos",
    "Relación calidad-precio",
    "Tiempo para pagar y despedida",
    "Rapidez en la atención"
]

LOCALES = ["L1", "L3", "L4", "L5"]
# Intervalo de actualizacion del dashboard
ACTUALIZACION_SEGUNDOS = 3600

@st.cache_data(ttl=ACTUALIZACION_SEGUNDOS)
def preparar_datos(datos):
    return datos.copy()

def calcular_nps(valores):
    numeros = pd.to_numeric(valores, errors="coerce")
    numeros = numeros[numeros.between(0, 10)]
    if numeros.empty:
        return None
    promotores = (numeros >= 9).sum()
    detractores = (numeros <= 6).sum()
    return round(100 * (promotores - detractores) / len(numeros), 1)

def calcular_nps_atributo(valores):
    respuestas = valores.dropna().astype(str).str.strip().str.lower()
    validas = respuestas[respuestas.isin([
        "muy bueno", "bueno", "regular", "malo", "muy malo"
    ])]
    if validas.empty:
        return None
    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(["malo", "muy malo"]).sum()
    return round(100 * (promotores - detractores) / len(validas), 1)

st.title("🍲 CALDOS DORIS")
st.subheader("Dashboard Ejecutivo de Experiencia del Cliente")
st.caption("NPS, satisfacción por atributos, comentarios y participación")

# La conexión de lectura a OneDrive se configurará en el servidor.
# No se publican respuestas de clientes ni credenciales en GitHub.
@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)

try:
    df, estado_locales = cargar_encuestas()
    conexion_correcta = not df.empty
except Exception:
    df = pd.DataFrame()
    estado_locales = {}
    conexion_correcta = False

if not conexion_correcta:
    st.warning(
        "Conexion de OneDrive pendiente de autorizacion. "
        "Los resultados reales aun no estan disponibles."
    )
local = st.sidebar.selectbox(
    "Local",
    ["Todos los locales"] + LOCALES
)

st.sidebar.markdown("### Filtros")
st.sidebar.caption("El filtro de fechas se habilitará al conectar los datos.")

if df.empty:
    st.info(
        "Dashboard preparado. Pendiente de conectar las cuatro "
        "bases Excel de OneDrive para mostrar resultados reales."
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("NPS general", "Pendiente")
    c2.metric("Encuestas válidas", "Pendiente")
    c3.metric("Locales configurados", "4")

    st.markdown("### NPS adaptado por atributo")
    st.write("Se calculará para los ocho atributos de la encuesta.")

    st.markdown("### Comparativo de locales")
    st.write("L1 · L3 · L4 · L5")

    st.markdown("### Insights de comentarios")
    st.write("Felicitaciones, quejas, sugerencias y oportunidades de mejora.")

    st.markdown("### Ranking de mozos")
    st.write("Participación de encuestados, ordenada de mayor a menor.")

    st.markdown("### Anexo diario")
    st.write("Cantidad de encuestados y NPS por día y local.")

else:
    if local != "Todos los locales":
        df = df[df["Local"] == local]

    columna_nps = next(
        (c for c in df.columns if "qué tan probable" in c.lower()),
        None
    )

    if columna_nps:
        nps = calcular_nps(df[columna_nps])
        st.metric("NPS", f"{nps:+.1f}" if nps is not None else "Sin datos")

    st.markdown("### NPS adaptado por atributo")
    resultados = []

    for atributo in ATRIBUTOS:
        columna = next(
            (c for c in df.columns if atributo.lower() in c.lower()),
            None
        )
        if columna:
            valor = calcular_nps_atributo(df[columna])
            if valor is not None:
                resultados.append({
                    "Atributo": atributo,
                    "Índice": valor
                })

    if resultados:
        tabla = pd.DataFrame(resultados)
        fig = px.bar(
            tabla,
            x="Índice",
            y="Atributo",
            orientation="h",
            range_x=[-100, 100],
            color_discrete_sequence=[NARANJA]
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Análisis de encuestados")
    st.dataframe(
        pd.DataFrame({
            "Indicador": ["Respuestas disponibles"],
            "Valor": [len(df)]
        }),
        hide_index=True
    )

st.divider()
st.caption("Caldos Doris | Panel ejecutivo de satisfacción")
