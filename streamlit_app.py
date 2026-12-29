
from datetime import datetime
from zoneinfo import ZoneInfo
import re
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
    layout="wide"
)

CREMA = "#FBF5EA"
CHOCOLATE = "#35190F"
MARRON = "#512918"
TERRACOTA = "#C76A3B"

LOCALES = ["L1", "L3", "L4", "L5"]

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo",
    4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre",
    10: "Octubre", 11: "Noviembre", 12: "Diciembre"
}

ATRIBUTOS = {
    "Calidad y sabor": "Calidad y sabor de los platos",
    "Amabilidad": "Amabilidad del personal",
    "Limpieza": "Limpieza del restaurante",
    "Ambiente": "Ambiente del restaurante",
    "Presentación": "Presentación de los platos",
    "Relación calidad-precio": "Relación calidad",
    "Pago y despedida": "Tiempo para pagar y despedida",
    "Rapidez": "Rapidez en la atención"
}

SEMAFORO = {
    "Rojo": "#DC2626",
    "Amarillo": "#EAB308",
    "Verde": "#16A34A"
}

COLORES_LOCALES = {
    "L1": "#C76A3B",
    "L3": "#512918",
    "L4": "#D7A16B",
    "L5": "#936047"
}

st.markdown("""
<style>
.stApp {
    background-color: #FBF5EA;
    color: #35190F;
}
h1, h2, h3 {
    color: #35190F !important;
    font-family: Georgia, serif;
}
section[data-testid="stSidebar"] {
    background-color: #F1E4D2;
}
div[data-testid="stMetric"] {
    background: white;
    border-top: 4px solid #C76A3B;
    padding: 15px;
    border-radius: 12px;
}
div[data-testid="stMetricValue"] {
    color: #35190F;
}
.hero {
    background: #35190F;
    color: #FBF5EA;
    padding: 30px;
    border-radius: 12px;
    margin-bottom: 25px;
}
.hero h1 {
    color: #FBF5EA !important;
    font-family: Georgia, serif;
}
.hero p {
    color: #E7C6A5;
}
</style>
""", unsafe_allow_html=True)


def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(
        c for c in texto if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", texto.lower()).strip()


def nps_atributo(serie):
    respuestas = serie.dropna().map(normalizar)
    validas = respuestas[
        respuestas.isin((
            "muy bueno", "bueno", "regular",
            "malo", "muy malo"
        ))
    ]

    if validas.empty:
        return None

    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(("malo", "muy malo")).sum()

    return round(
        100 * (promotores - detractores) / len(validas), 1
    )


def estado(valor):
    if valor < 60:
        return "Rojo"
    if valor < 80:
        return "Amarillo"
    return "Verde"


def obtener_atributos(df):
    filas = []

    for nombre, busqueda in ATRIBUTOS.items():
        columna = buscar_columna(df, busqueda)

        if columna is not None:
            valor = nps_atributo(df[columna])

            if valor is not None:
                filas.append({
                    "Atributo": nombre,
                    "NPS": valor,
                    "Estado": estado(valor)
                })

    return pd.DataFrame(
        filas, columns=["Atributo", "NPS", "Estado"]
    )


def grafico_atributos(tabla, altura=440):
    tabla = tabla.sort_values("NPS")
    minimo = -105 if (tabla["NPS"] < 0).any() else 0

    fig = px.bar(
        tabla,
        x="NPS",
        y="Atributo",
        orientation="h",
        color="Estado",
        text="NPS",
        range_x=[minimo, 105],
        color_discrete_map=SEMAFORO
    )

    fig.update_traces(
        texttemplate="%{text:.1f}",
        textposition="outside",
        cliponaxis=False
    )

    fig.update_layout(
        height=altura,
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="NPS adaptado",
        yaxis_title="",
        margin=dict(l=10, r=45, t=15, b=30)
    )

    return fig


def lectura_atributos(tabla, local):
    if tabla.empty:
        return "Sin datos suficientes."

    mejor = tabla.loc[tabla["NPS"].idxmax()]
    peor = tabla.loc[tabla["NPS"].idxmin()]
    criticos = tabla[tabla["NPS"] < 60]

    fortaleza = mejor["Atributo"]
    prioridad = peor["Atributo"]
    valor_mejor = float(mejor["NPS"])
    valor_peor = float(peor["NPS"])

    return (
        f"{local}: Fortaleza en {fortaleza} "
        f"({valor_mejor:.1f}). "
        f"Prioridad en {prioridad} "
        f"({valor_peor:.1f}). "
        f"{len(criticos)} atributos críticos."
    )


# CLASIFICACION DE LA VOZ DEL CLIENTE

REGLAS = [
    ("Queja", "Demora", [
        "demora", "demoro", "tardanza", "tardaron",
        "mucho tiempo", "esperamos demasiado",
        "espera larga", "servicio lento"
    ]),
    ("Queja", "Atención", [
        "mala atencion", "mal servicio", "descortes",
        "pesima atencion", "no atendieron",
        "trato malo", "trato pesimo"
    ]),
    ("Queja", "Comida", [
        "comida fria", "caldo frio", "sin sabor",
        "insipido", "muy salado", "mal sabor",
        "plato frio", "no estaba rico"
    ]),
    ("Queja", "Limpieza", [
        "sucio", "sucia", "falta de limpieza",
        "mesa sucia", "bano sucio"
    ]),
    ("Queja", "Precio", [
        "muy caro", "demasiado caro",
        "precio elevado", "precio excesivo"
    ]),
    ("Sugerencia", "Servicio", [
        "deberian mejorar", "podrian mejorar",
        "mejorar la atencion", "mas personal",
        "agilizar", "reducir la espera"
    ]),
    ("Sugerencia", "Carta y productos", [
        "mas variedad", "nuevos platos",
        "agregar platos", "ampliar la carta",
        "mas opciones"
    ]),
    ("Sugerencia", "Instalaciones", [
        "mas espacio", "mejorar el ambiente",
        "mejorar los banos", "mas mesas",
        "mejor ventilacion"
    ]),
    ("Felicitación", "Sabor y comida", [
        "delicioso", "muy rico", "riquisimo",
        "excelente sabor", "buena sazon",
        "buena comida", "excelente comida"
    ]),
    ("Felicitación", "Atención", [
        "buena atencion", "excelente atencion",
        "buen servicio", "muy amable",
        "personal amable", "trato excelente"
    ]),
    ("Felicitación", "Rapidez", [
        "atencion rapida", "servicio rapido",
        "sin demora", "muy rapido"
    ]),
    ("Felicitación", "Experiencia general", [
        "todo excelente", "todo muy bueno",
        "muy buena experiencia", "recomendado",
        "me encanto", "todo perfecto"
    ])
]


def clasificar_comentario(valor):
    texto = normalizar(valor)

    if texto in ("", "nan", "none", "sin comentario"):
        return None

    encontrados = []

    for tipo, tema, palabras in REGLAS:
        if any(palabra in texto for palabra in palabras):
            encontrados.append((tipo, tema))

    tipos = set(item[0] for item in encontrados)

    if "Queja" in tipos and "Felicitación" in tipos:
        return "Mixto | Elogio y queja"

    if encontrados:
        tipo, tema = encontrados[0]
        return tipo + " | " + tema

    return "Sin clasificar | Revisión necesaria"


@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)


# ENCABEZADO

st.markdown("""
<div class="hero">
    <p>CALDOS DORIS · INTELIGENCIA COMERCIAL</p>
    <h1>La experiencia que nos distingue.</h1>
    <p>Dashboard Ejecutivo Estratégico de Experiencia del Cliente</p>
</div>
""", unsafe_allow_html=True)

try:
    base, estado_archivos = cargar_encuestas()
except Exception:
    st.error("No fue posible consultar OneDrive.")
    st.stop()

if base.empty:
    st.warning("No se encontraron encuestas.")
    st.stop()

base = base.copy()

col_fecha = buscar_columna(base, "hora de finalizacion")

if col_fecha is None:
    st.error("No se encontró la fecha de finalización.")
    st.stop()

base["_fecha"] = pd.to_datetime(
    base[col_fecha],
    errors="coerce",
    dayfirst=True
).dt.date

hoy = datetime.now(ZoneInfo("America/Lima")).date()

# FILTROS

st.sidebar.markdown("## Filtros ejecutivos")

local = st.sidebar.selectbox(
    "Local",
    ["Todos los locales"] + LOCALES
)

fechas = base["_fecha"].dropna()
anios = sorted(
    set(fecha.year for fecha in fechas),
    reverse=True
)

anio = st.sidebar.selectbox(
    "Año", ["Todos los años"] + anios
)

mes = st.sidebar.selectbox(
    "Mes", ["Todos los meses"] + list(MESES.values())
)

vista = base.copy()

if local != "Todos los locales":
    vista = vista[vista["Local"] == local]

if anio != "Todos los años":
    vista = vista[
        vista["_fecha"].map(
            lambda f: pd.notna(f) and f.year == anio
        )
    ]

if mes != "Todos los meses":
    numero_mes = next(
        numero for numero, nombre in MESES.items()
        if nombre == mes
    )

    vista = vista[
        vista["_fecha"].map(
            lambda f: pd.notna(f) and f.month == numero_mes
        )
    ]

# NPS PRINCIPAL

st.markdown("## NPS de recomendación")

nps_general = resumen_nps(vista) if not vista.empty else None

c1, c2 = st.columns(2)

c1.metric(
    "NPS principal",
    f"{nps_general:+.1f}" if nps_general is not None else "Sin datos"
)

c2.metric(
    "Encuestas acumuladas del período",
    len(vista)
)

st.markdown("### NPS por local")

nps_locales = []

for codigo in LOCALES:
    grupo = vista[vista["Local"] == codigo]

    if not grupo.empty:
        valor = resumen_nps(grupo)

        if valor is not None:
            nps_locales.append({
                "Local": codigo,
                "NPS": valor
            })

if nps_locales:
    tabla_nps = pd.DataFrame(nps_locales)

    fig_nps = px.bar(
        tabla_nps,
        x="Local",
        y="NPS",
        text="NPS",
        range_y=[-100, 100],
        color_discrete_sequence=[TERRACOTA]
    )

    fig_nps.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA
    )

    st.plotly_chart(fig_nps, use_container_width=True)

# PARTICIPACION DE HOY

st.markdown("## Encuestados de hoy por local")

base_hoy = base[base["_fecha"] == hoy]

columnas = st.columns(4)

for i, codigo in enumerate(LOCALES):
    cantidad = len(
        base_hoy[base_hoy["Local"] == codigo]
    )

    columnas[i].metric(codigo, cantidad)

# NPS ADAPTADO POR ATRIBUTO

st.divider()
st.markdown("## NPS adaptado por atributo")

st.caption(
    "Muy bueno = promotor; Bueno y Regular = pasivos; "
    "Malo y Muy malo = detractores."
)

st.markdown(
    "🔴 Menos de 60 | 🟡 60 a menos de 80 | 🟢 80 o más"
)

atributos = obtener_atributos(vista)

if not atributos.empty:
    st.plotly_chart(
        grafico_atributos(atributos),
        use_container_width=True
    )

    st.info(
        lectura_atributos(atributos, "Resultado general")
    )

st.markdown("### Diagnóstico por local")

columnas_locales = st.columns(2)

for i, codigo in enumerate(LOCALES):
    grupo = vista[vista["Local"] == codigo]
    tabla = obtener_atributos(grupo)

    with columnas_locales[i % 2\]:
        st.markdown("#### " + codigo)

        if not tabla.empty:
            st.plotly_chart(
                grafico_atributos(tabla, altura=350),
                use_container_width=True,
                key="grafico_" + codigo
            )

            st.caption(
                lectura_atributos(tabla, codigo)
            )
        else:
            st.info("Sin datos para este local.")

# VOZ DEL CLIENTE

st.divider()
st.markdown("## Voz del cliente")

col_comentario = buscar_columna(
    vista, "principal razon de la calificacion"
)

if col_comentario is not None:
    clasificados = (
        vista[col_comentario]
        .map(clasificar_comentario)
        .dropna()
    )

    if not clasificados.empty:
        conteos = (
            clasificados.value_counts()
            .rename_axis("Insight")
            .reset_index(name="Comentarios")
        )

        fig = px.bar(
            conteos.sort_values("Comentarios"),
            x="Comentarios",
            y="Insight",
            orientation="h",
            text="Comentarios",
            color_discrete_sequence=[MARRON]
        )

        fig.update_layout(
            paper_bgcolor=CREMA,
            plot_bgcolor=CREMA,
            yaxis_title=""
        )

        st.plotly_chart(fig, use_container_width=True)

        principal = conteos.iloc[0]
        st.info(
            "Insight más frecuente: "
            + str(principal["Insight"])
            + " (" + str(principal["Comentarios"]) + " comentarios)"
        )

        sin_clasificar = int(
            (clasificados == "Sin clasificar | Revisión necesaria").sum()
        )
        if sin_clasificar:
            st.caption(
                str(sin_clasificar)
                + " comentarios requieren revisión cualitativa."
            )
    else:
        st.info("No hay comentarios clasificables.")
else:
    st.info("No se encontró la columna de comentarios.")

# RANKING DE MOZOS

st.divider()
st.markdown("## Ranking de mozos")

mozos = ranking_mozos(vista)

if not mozos.empty:
    fig_mozos = px.bar(
        mozos.head(15).sort_values("Encuestas"),
        x="Encuestas",
        y="Mozo",
        orientation="h",
        text="Encuestas",
        color_discrete_sequence=[TERRACOTA]
    )

    fig_mozos.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        yaxis_title=""
    )

    st.plotly_chart(fig_mozos, use_container_width=True)

# ANEXO DIARIO

st.divider()
st.markdown("## Anexo · Evolución diaria")

diario = (
    base.dropna(subset=["_fecha"])
    .groupby(["_fecha", "Local"])
    .size()
    .reset_index(name="Encuestas")
)

if not diario.empty:
    fig_diario = px.bar(
        diario,
        x="_fecha",
        y="Encuestas",
        color="Local",
        barmode="group",
        text="Encuestas",
        category_orders={"Local": LOCALES},
        color_discrete_map=COLORES_LOCALES
    )

    fig_diario.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="Fecha",
        yaxis_title="Encuestas"
    )

    st.plotly_chart(fig_diario, use_container_width=True)

st.divider()
st.caption(
    "CALDOS DORIS | Dashboard Ejecutivo Estratégico | "
    "Fuente: OneDrive personal"
)
