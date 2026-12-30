
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re
import unicodedata

import pandas as pd
import plotly.express as px
import streamlit as st

from autenticacion import obtener_token
from onedrive import consolidar_encuestas
from analisis import buscar_columna, resumen_nps, ranking_mozos


# CONFIGURACION GENERAL

st.set_page_config(
    page_title="Caldos Doris | Dashboard Ejecutivo",
    page_icon="🍲",
    layout="wide",
    initial_sidebar_state="auto",
)

CREMA = "#FBF5EA"
CHOCOLATE = "#35190F"
MARRON = "#512918"
TERRACOTA = "#C76A3B"

LOCALES = ["L1", "L3", "L4", "L5"]

COLORES_LOCALES = {
    "L1": "#C76A3B",
    "L3": "#512918",
    "L4": "#D7A16B",
    "L5": "#936047",
}

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo",
    4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre",
    10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}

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

SEMAFORO = {
    "Rojo": "#DC2626",
    "Amarillo": "#EAB308",
    "Verde": "#16A34A",
}


# ESTILO VISUAL Y MOVIL

st.markdown("""
<style>
.stApp {
    background-color: #FBF5EA;
    color: #35190F;
}
h1, h2, h3 {
    color: #35190F;
    font-family: Georgia, serif;
}
section[data-testid="stSidebar"] {
    background-color: #F1E4D2;
}
div[data-testid="stMetric"] {
    background: white;
    border-top: 4px solid #C76A3B;
    padding: 16px;
    border-radius: 12px;
}
.hero {
    background-color: #35190F;
    padding: 28px;
    border-radius: 14px;
    margin-bottom: 22px;
}
.hero h1 {
    color: #FBF5EA !important;
}
.hero p {
    color: #E7C6A5;
}
@media (max-width: 768px) {
    .block-container {
        padding: 1rem 0.75rem;
    }
    h1 {
        font-size: 1.7rem !important;
    }
    h2 {
        font-size: 1.35rem !important;
    }
    div[data-testid="stMetric"] {
        padding: 12px;
    }
    .hero {
        padding: 18px;
    }
    .hero h1 {
        font-size: 1.55rem !important;
    }
}
</style>
""", unsafe_allow_html=True)


# FUNCIONES AUXILIARES

def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(
        c for c in texto if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", texto.lower()).strip()


def calcular_turno_y_fecha(local, fecha_hora):
    fecha = pd.to_datetime(fecha_hora, errors="coerce")

    if pd.isna(fecha):
        return "Sin hora", pd.NaT

    if local not in ("L1", "L5"):
        return "General", fecha.date()

    minutos = fecha.hour * 60 + fecha.minute

    if 480 <= minutos < 810:
        return "Mañana", fecha.date()

    if minutos >= 1080:
        return "Noche", fecha.date()

    if minutos < 60:
        return (
            "Noche",
            (fecha - pd.Timedelta(days=1)).date()
        )

    return "Fuera de turno", fecha.date()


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
    detractores = validas.isin(
        ("malo", "muy malo")
    ).sum()

    return round(
        100 * (promotores - detractores) / len(validas),
        1
    )


def estado_nps(valor):
    if valor < 60:
        return "Rojo"
    if valor < 80:
        return "Amarillo"
    return "Verde"


def obtener_atributos(datos):
    filas = []

    for nombre, busqueda in ATRIBUTOS.items():
        columna = buscar_columna(datos, busqueda)

        if columna is not None:
            valor = nps_atributo(datos[columna])

            if valor is not None:
                filas.append({
                    "Atributo": nombre,
                    "NPS": valor,
                    "Estado": estado_nps(valor),
                })

    return pd.DataFrame(
        filas,
        columns=["Atributo", "NPS", "Estado"]
    )


def grafico_atributos(tabla, altura=430):
    orden = tabla.sort_values("NPS")
    minimo = -105 if (orden["NPS"] < 0).any() else 0

    fig = px.bar(
        orden,
        x="NPS",
        y="Atributo",
        color="Estado",
        orientation="h",
        text="NPS",
        range_x=[minimo, 105],
        color_discrete_map=SEMAFORO,
    )

    fig.update_traces(
        texttemplate="%{text:.1f}",
        textposition="outside",
        cliponaxis=False,
    )

    fig.update_layout(
        height=altura,
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="NPS adaptado (puntos)",
        yaxis_title="",
        margin=dict(l=10, r=45, t=15, b=30),
    )

    return fig


# FUNCION CORREGIDA: SIN BARRAS INVERTIDAS

def lectura_atributos(tabla, nombre):
    if tabla.empty:
        return "Sin datos suficientes."

    mejor = tabla.loc[tabla["NPS"].idxmax()]
    menor = tabla.loc[tabla["NPS"].idxmin()]
    criticos = tabla[tabla["NPS"] < 60]

    nombre_mejor = mejor["Atributo"]
    valor_mejor = float(mejor["NPS"])
    nombre_menor = menor["Atributo"]
    valor_menor = float(menor["NPS"])

    return (
        f"{nombre}: fortaleza en {nombre_mejor} "
        f"({valor_mejor:.1f}). "
        f"Prioridad en {nombre_menor} "
        f"({valor_menor:.1f}). "
        f"{len(criticos)} atributos por debajo de 60."
    )


# CLASIFICACION DE COMENTARIOS

REGLAS = [
    ("Queja", "Demora", [
        "demora", "demoro", "tardanza", "tardaron",
        "servicio lento", "espera larga"
    ]),
    ("Queja", "Atención", [
        "mala atencion", "mal servicio", "descortes",
        "pesima atencion", "no atendieron"
    ]),
    ("Queja", "Comida", [
        "comida fria", "caldo frio", "sin sabor",
        "insipido", "muy salado", "mal sabor"
    ]),
    ("Queja", "Limpieza", [
        "sucio", "sucia", "falta de limpieza"
    ]),
    ("Queja", "Precio", [
        "muy caro", "demasiado caro", "precio elevado"
    ]),
    ("Sugerencia", "Servicio", [
        "deberian mejorar", "podrian mejorar",
        "mas personal", "agilizar"
    ]),
    ("Sugerencia", "Carta", [
        "mas variedad", "nuevos platos",
        "ampliar la carta", "mas opciones"
    ]),
    ("Sugerencia", "Instalaciones", [
        "mas espacio", "mejor ventilacion",
        "mas mesas", "mejorar el ambiente"
    ]),
    ("Felicitación", "Comida", [
        "delicioso", "muy rico", "riquisimo",
        "excelente sabor", "buena sazon"
    ]),
    ("Felicitación", "Atención", [
        "buena atencion", "excelente atencion",
        "buen servicio", "muy amable"
    ]),
    ("Felicitación", "Rapidez", [
        "atencion rapida", "servicio rapido",
        "sin demora"
    ]),
    ("Felicitación", "Experiencia general", [
        "todo excelente", "todo muy bueno",
        "me encanto", "todo perfecto"
    ]),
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


# CARGA DESDE ONEDRIVE

@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)


# ENCABEZADO

st.markdown("""
<div class="hero">
    <p>CALDOS DORIS · INTELIGENCIA COMERCIAL</p>
    <h1>La experiencia que nos distingue.</h1>
    <p>Dashboard Ejecutivo Estratégico</p>
</div>
""", unsafe_allow_html=True)


# ACTUALIZACION MANUAL

if st.sidebar.button(
    "🔄 Actualizar datos de OneDrive",
    use_container_width=True
):
    cargar_encuestas.clear()
    st.rerun()


# DATOS

try:
    base, estado_archivos = cargar_encuestas()
except Exception as error:
    st.error(
        "No fue posible consultar OneDrive. "
        "Revisa la autorización y la conexión."
    )
    st.caption(f"Detalle técnico: {type(error).__name__}")
    st.stop()

if base.empty:
    st.warning("No se encontraron encuestas.")
    st.stop()

base = base.copy()

col_fecha = buscar_columna(
    base, "hora de finalizacion"
)

if col_fecha is None:
    st.error(
        "No se encontró la columna de fecha de finalización."
    )
    st.stop()

base["_fecha_hora"] = pd.to_datetime(
    base[col_fecha],
    errors="coerce",
    dayfirst=True,
)

resultados_turno = base.apply(
    lambda fila: calcular_turno_y_fecha(
        fila["Local"], fila["_fecha_hora"]
    ),
    axis=1,
)

base["Turno"] = resultados_turno.map(lambda x: x[0])
base["_fecha_operativa"] = resultados_turno.map(
    lambda x: x[1]
)

hoy = datetime.now(
    ZoneInfo("America/Lima")
).date()


# FILTROS EJECUTIVOS

st.sidebar.markdown("## Filtros ejecutivos")

local = st.sidebar.selectbox(
    "Local",
    ["Todos los locales"] + LOCALES
)

turno = "Todos los turnos"

if local in ("L1", "L5"):
    turno = st.sidebar.selectbox(
        "Turno",
        ["Todos los turnos", "Mañana", "Noche"]
    )

fechas = base["_fecha_operativa"].dropna()

anios = sorted(
    set(fecha.year for fecha in fechas),
    reverse=True,
)

anio = st.sidebar.selectbox(
    "Año",
    ["Todos los años"] + anios
)

mes = st.sidebar.selectbox(
    "Mes",
    ["Todos los meses"] + list(MESES.values())
)

periodo = st.sidebar.selectbox(
    "Período",
    ["Últimos 7 días", "Hoy", "Ayer"],
    index=0,
)

if periodo == "Hoy":
    inicio = hoy
    fin = hoy
elif periodo == "Ayer":
    inicio = hoy - timedelta(days=1)
    fin = inicio
else:
    inicio = hoy - timedelta(days=6)
    fin = hoy


# APLICACION DE TODOS LOS FILTROS

vista = base.copy()

if local != "Todos los locales":
    vista = vista[vista["Local"] == local]

if turno != "Todos los turnos":
    vista = vista[vista["Turno"] == turno]

if anio != "Todos los años":
    vista = vista[
        vista["_fecha_operativa"].map(
            lambda f: pd.notna(f) and f.year == anio
        )
    ]

if mes != "Todos los meses":
    numero_mes = next(
        numero for numero, nombre in MESES.items()
        if nombre == mes
    )

    vista = vista[
        vista["_fecha_operativa"].map(
            lambda f: pd.notna(f) and f.month == numero_mes
        )
    ]

vista = vista[
    vista["_fecha_operativa"].map(
        lambda f: pd.notna(f) and inicio <= f <= fin
    )
].copy()

st.caption(
    f"Período seleccionado: {inicio:%d/%m/%Y} "
    f"al {fin:%d/%m/%Y}"
)


# NPS PRINCIPAL

st.markdown("## NPS de recomendación")

nps = resumen_nps(vista) if not vista.empty else None

c1, c2 = st.columns(2)

c1.metric(
    "NPS principal",
    f"{nps:+.1f}" if nps is not None else "Sin datos"
)

c2.metric(
    "Encuestas del período",
    len(vista)
)


# NPS POR LOCAL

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

    minimo = (
        -100 if (tabla_nps["NPS"] < 0).any() else 0
    )

    fig_nps = px.bar(
        tabla_nps,
        x="Local",
        y="NPS",
        text="NPS",
        range_y=[minimo, 105],
        color_discrete_sequence=[TERRACOTA],
    )

    fig_nps.update_traces(
        texttemplate="%{text:.1f}",
        textposition="outside"
    )

    fig_nps.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
    )

    st.plotly_chart(
        fig_nps,
        use_container_width=True
    )
else:
    st.info("No hay datos de NPS para el período.")


# PARTICIPACION POR PERIODO

st.divider()
st.markdown("## Participación de encuestados por período")

if periodo == "Últimos 7 días":
    fechas_grafico = pd.date_range(
        start=inicio,
        end=fin,
        freq="D"
    ).strftime("%Y-%m-%d").tolist()

    resumen = (
        vista.assign(
            Fecha=vista["_fecha_operativa"].astype(str)
        )
        .groupby(["Fecha", "Local"])
        .size()
        .reset_index(name="Encuestas")
    )

    locales_grafico = (
        [local] if local != "Todos los locales"
        else LOCALES
    )

    indice = pd.MultiIndex.from_product(
        [fechas_grafico, locales_grafico],
        names=["Fecha", "Local"]
    )

    resumen = (
        resumen.set_index(["Fecha", "Local"])
        .reindex(indice, fill_value=0)
        .reset_index()
    )

    fig_participacion = px.bar(
        resumen,
        x="Fecha",
        y="Encuestas",
        color="Local",
        barmode="group",
        category_orders={
            "Fecha": fechas_grafico,
            "Local": LOCALES
        },
        color_discrete_map=COLORES_LOCALES,
    )

else:
    resumen = (
        vista.groupby("Local")
        .size()
        .reindex(LOCALES, fill_value=0)
        .reset_index(name="Encuestas")
    )

    if local != "Todos los locales":
        resumen = resumen[
            resumen["Local"] == local
        ]

    fig_participacion = px.bar(
        resumen,
        x="Local",
        y="Encuestas",
        color="Local",
        text="Encuestas",
        color_discrete_map=COLORES_LOCALES,
    )

    fig_participacion.update_traces(
        textposition="outside"
    )

fig_participacion.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    xaxis_title="",
    yaxis_title="Número de encuestas",
    legend_title_text="Local",
    margin=dict(l=10, r=10, t=20, b=35),
)

st.plotly_chart(
    fig_participacion,
    use_container_width=True,
    config={"displayModeBar": False},
)

st.caption(
    "Las barras representan encuestas registradas "
    "según la fecha operativa y los filtros seleccionados."
)


# ENCUESTADOS POR LOCAL Y TURNO

st.markdown("## Encuestados por local y turno")

columnas = st.columns(4)

for columna, codigo in zip(columnas, LOCALES):
    datos_local = vista[vista["Local"] == codigo]

    with columna:
        st.markdown("#### " + codigo)

        if codigo in ("L1", "L5"):
            manana = int(
                (datos_local["Turno"] == "Mañana").sum()
            )
            noche = int(
                (datos_local["Turno"] == "Noche").sum()
            )

            st.metric("Mañana", manana)
            st.metric("Noche", noche)
            st.caption(
                f"Total de turnos: {manana + noche}"
            )
        else:
            st.metric(
                "Total del período",
                len(datos_local)
            )

st.caption(
    "L1 y L5: mañana de 08:00 a 13:30; "
    "noche de 18:00 a 01:00 del día siguiente. "
    "L3 y L4: total del período."
)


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
        use_container_width=True,
    )
    st.info(
        lectura_atributos(atributos, "General")
    )
else:
    st.info(
        "No hay evaluaciones de atributos "
        "en el período seleccionado."
    )


# DIAGNOSTICO POR LOCAL

st.markdown("### Diagnóstico de atributos por local")

for codigo in LOCALES:
    grupo = vista[vista["Local"] == codigo]
    tabla = obtener_atributos(grupo)

    st.markdown("#### Local " + codigo)

    if not tabla.empty:
        st.plotly_chart(
            grafico_atributos(tabla, altura=350),
            use_container_width=True,
            key="atributos_" + codigo,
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

        fig_comentarios = px.bar(
            conteos.sort_values("Comentarios"),
            x="Comentarios",
            y="Insight",
            orientation="h",
            text="Comentarios",
            color_discrete_sequence=[MARRON],
        )

        fig_comentarios.update_layout(
            paper_bgcolor=CREMA,
            plot_bgcolor=CREMA,
            yaxis_title="",
        )

        st.plotly_chart(
            fig_comentarios,
            use_container_width=True,
        )

        pendientes = int(
            (
                clasificados ==
                "Sin clasificar | Revisión necesaria"
            ).sum()
        )

        if pendientes:
            st.caption(
                f"{pendientes} comentarios requieren "
                "revisión cualitativa."
            )
    else:
        st.info(
            "No hay comentarios clasificables "
            "en el período."
        )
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
        color_discrete_sequence=[TERRACOTA],
    )

    fig_mozos.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        yaxis_title="",
    )

    st.plotly_chart(
        fig_mozos,
        use_container_width=True,
    )
else:
    st.info(
        "No hay información de mozos "
        "para el período seleccionado."
    )


# ANEXO DIARIO

st.divider()
st.markdown("## Anexo · Evolución diaria")

diario = (
    vista.dropna(subset=["_fecha_operativa"])
    .groupby(["_fecha_operativa", "Local", "Turno"])
    .size()
    .reset_index(name="Encuestas")
)

if not diario.empty:
    fig_diario = px.bar(
        diario,
        x="_fecha_operativa",
        y="Encuestas",
        color="Local",
        pattern_shape="Turno",
        barmode="group",
        category_orders={"Local": LOCALES},
        color_discrete_map=COLORES_LOCALES,
    )

    fig_diario.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="Fecha operativa",
        yaxis_title="Encuestas",
    )

    st.plotly_chart(
        fig_diario,
        use_container_width=True,
    )
else:
    st.info(
        "No hay encuestas en el período seleccionado."
    )


# PIE DE PAGINA

st.divider()

st.caption(
    "CALDOS DORIS | Dashboard Ejecutivo Estratégico | "
    "Fuente: OneDrive personal"
)
