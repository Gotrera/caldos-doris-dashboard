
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
DORADO = "#D7A16B"

LOCALES = ["L1", "L3", "L4", "L5"]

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

COLORES = {
    "Rojo": "#DC2626",
    "Amarillo": "#EAB308",
    "Verde": "#16A34A",
}

COLORES_LOCALES = {
    "L1": "#C76A3B",
    "L3": "#512918",
    "L4": "#D7A16B",
    "L5": "#936047",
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
    section[data-testid="stSidebar"] {
        background-color: #F1E4D2;
    }
    div[data-testid="stMetric"] {
        background: white;
        border-top: 4px solid #C76A3B;
        padding: 16px;
        border-radius: 12px;
    }
    div[data-testid="stMetricValue"] {
        color: #35190F;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor))
    return "".join(
        caracter for caracter in texto
        if not unicodedata.combining(caracter)
    ).strip().lower()


def calcular_nps_atributo(serie):
    respuestas = serie.dropna().map(normalizar)
    opciones = (
        "muy bueno", "bueno", "regular", "malo", "muy malo"
    )
    validas = respuestas[respuestas.isin(opciones)]

    if validas.empty:
        return None

    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(("malo", "muy malo")).sum()

    resultado = 100 * (promotores - detractores) / len(validas)
    return round(float(resultado), 1)


def semaforo(valor):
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
            valor = calcular_nps_atributo(df[columna])

            if valor is not None:
                filas.append({
                    "Atributo": nombre,
                    "NPS": valor,
                    "Estado": semaforo(valor),
                })

    return pd.DataFrame(
        filas, columns=["Atributo", "NPS", "Estado"]
    )


def grafico_nps(tabla, altura=430):
    orden = tabla.sort_values("NPS", ascending=True)

    fig = px.bar(
        orden,
        x="NPS",
        y="Atributo",
        color="Estado",
        orientation="h",
        text="NPS",
        color_discrete_map=COLORES,
        range_x=[0, 105] if (orden["NPS"] >= 0).all()
        else [-105, 105],
    )

    fig.update_traces(
        texttemplate="%{text:.1f}",
        textposition="outside",
        cliponaxis=False,
    )

    fig.add_vline(
        x=0,
        line_color=CHOCOLATE,
        line_width=1,
    )

    fig.update_layout(
        height=altura,
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="NPS adaptado (puntos)",
        yaxis_title="",
        legend_title_text="Estado",
        margin=dict(l=10, r=45, t=20, b=30),
    )

    return fig


def insight_atributos(tabla, nombre_local):
    if tabla.empty:
        return "Sin respuestas suficientes."

    mejor = tabla.loc[tabla["NPS"].idxmax()]
    menor = tabla.loc[tabla["NPS"].idxmin()]
    criticos = tabla[tabla["NPS"] < 60]

    nombre_mejor = mejor["Atributo"]
    valor_mejor = float(mejor["NPS"])
    nombre_menor = menor["Atributo"]
    valor_menor = float(menor["NPS"])

    mensaje = (
        f"**{nombre_local}:** Fortaleza en "
        f"{nombre_mejor} ({valor_mejor:.1f}). "
        f"Prioridad en {nombre_menor} "
        f"({valor_menor:.1f})."
    )

    if not criticos.empty:
        mensaje += (
            f" {len(criticos)} atributo(s) "
            "por debajo de 60 puntos."
        )

    return mensaje


def clasificar_comentario(valor):
    texto = normalizar(valor)

    if texto in ("", "nan", "none"):
        return None

    reglas = [
        ("Queja", "Demora",
         ["mucha demora", "demasiada espera",
          "tardaron", "muy lento", "demoro"]),
        ("Queja", "Atención",
         ["mala atencion", "mal servicio",
          "descortes", "pesima atencion"]),
        ("Queja", "Comida",
         ["comida fria", "sin sabor", "insipido",
          "muy salado", "mal sabor"]),
        ("Queja", "Limpieza",
         ["sucio", "sucia", "falta de limpieza"]),
        ("Queja", "Precio",
         ["muy caro", "precio elevado",
          "demasiado caro"]),
        ("Sugerencia", "Mejora del servicio",
         ["deberian", "sugiero", "podrian mejorar",
          "seria bueno", "me gustaria"]),
        ("Felicitación", "Comida",
         ["delicioso", "muy rico", "excelente sabor",
          "buena comida"]),
        ("Felicitación", "Atención",
         ["buena atencion", "excelente atencion",
          "buen servicio", "muy amable"]),
        ("Felicitación", "Experiencia general",
         ["excelente", "recomendado",
          "todo muy bueno", "muy buena experiencia"]),
    ]

    coincidencias = []

    for tipo, insight, palabras in reglas:
        if any(palabra in texto for palabra in palabras):
            coincidencias.append((tipo, insight))

    tipos = set(item[0] for item in coincidencias)

    if "Queja" in tipos and "Felicitación" in tipos:
        return "Mixto | Felicitación y queja"

    if coincidencias:
        tipo, insight = coincidencias[0]
        return tipo + " | " + insight

    return "Por revisar | Otro comentario"


@st.cache_data(ttl=3600, show_spinner=False)
def cargar_encuestas():
    token = obtener_token()
    return consolidar_encuestas(token)


# ENCABEZADO

st.caption("CALDOS DORIS / INTELIGENCIA COMERCIAL")
st.title("La experiencia que nos distingue.")
st.write(
    "Dashboard Ejecutivo Estratégico de Experiencia del Cliente"
)

try:
    base, estado_archivos = cargar_encuestas()
except Exception:
    st.error(
        "No fue posible consultar OneDrive. "
        "Revisa la autorización de Microsoft."
    )
    st.stop()

if base.empty:
    st.warning("OneDrive no devolvió encuestas.")
    st.stop()

base = base.copy()

col_fecha = buscar_columna(base, "hora de finalizacion")

if col_fecha is None:
    st.error("No se encontró la fecha de finalización.")
    st.stop()

base["_fecha"] = pd.to_datetime(
    base[col_fecha],
    errors="coerce",
    dayfirst=True,
).dt.date

hoy = datetime.now(ZoneInfo("America/Lima")).date()

inicio_semana = hoy - timedelta(days=6)
inicio_anterior = hoy - timedelta(days=13)
fin_anterior = hoy - timedelta(days=7)

# Conservar la base completa para indicadores operativos.

global_diario = (
    base.dropna(subset=["_fecha"])
    .groupby(["_fecha", "Local"])
    .size()
    .reset_index(name="Encuestas")
)


# FILTROS LATERALES

st.sidebar.markdown("## Filtros ejecutivos")

local = st.sidebar.selectbox(
    "Local",
    ["Todos los locales"] + LOCALES,
)

fechas = base["_fecha"].dropna()

anios = sorted(
    set(fecha.year for fecha in fechas),
    reverse=True,
)

anio = st.sidebar.selectbox(
    "Año",
    ["Todos los años"] + anios,
)

mes = st.sidebar.selectbox(
    "Mes",
    ["Todos los meses"] + list(MESES.values()),
)

vista = base.copy()

if local != "Todos los locales":
    vista = vista[vista["Local"] == local]

if anio != "Todos los años":
    vista = vista[
        vista["_fecha"].map(
            lambda fecha: pd.notna(fecha)
            and fecha.year == anio
        )
    ]

if mes != "Todos los meses":
    numero_mes = next(
        numero for numero, nombre in MESES.items()
        if nombre == mes
    )

    vista = vista[
        vista["_fecha"].map(
            lambda fecha: pd.notna(fecha)
            and fecha.month == numero_mes
        )
    ]

st.sidebar.caption(
    "Los indicadores de hoy y últimos 7 días "
    "usan las fechas actuales de Perú."
)


# RESUMEN EJECUTIVO

hoy_df = global_diario[
    global_diario["_fecha"] == hoy
]

semana_df = global_diario[
    global_diario["_fecha"].between(
        inicio_semana, hoy
    )
]

anterior_df = global_diario[
    global_diario["_fecha"].between(
        inicio_anterior, fin_anterior
    )
]

total_hoy = int(hoy_df["Encuestas"].sum())
total_semana = int(semana_df["Encuestas"].sum())
total_anterior = int(anterior_df["Encuestas"].sum())

nps = resumen_nps(vista) if not vista.empty else None

st.markdown("## Resumen ejecutivo")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "NPS de recomendación",
    f"{nps:+.1f}" if nps is not None else "Sin datos",
)
c2.metric("Encuestas hoy", total_hoy)
c3.metric(
    "Últimos 7 días",
    total_semana,
    delta=f"{total_semana - total_anterior:+d} vs. anterior",
)
c4.metric("Locales", len(LOCALES))


# PARTICIPACION DIARIA Y SEMANAL

st.markdown("## Participación de clientes")
st.markdown("### Hoy por local")

resumen_hoy = pd.DataFrame([
    {
        "Local": codigo,
        "Encuestas": int(
            hoy_df.loc[
                hoy_df["Local"] == codigo,
                "Encuestas"
            ].sum()
        ),
    }
    for codigo in LOCALES
])

fig_hoy = px.bar(
    resumen_hoy,
    x="Local",
    y="Encuestas",
    text="Encuestas",
    color="Local",
    color_discrete_map=COLORES_LOCALES,
    category_orders={"Local": LOCALES},
)

fig_hoy.update_traces(textposition="outside")

fig_hoy.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    showlegend=False,
    yaxis_title="Respuestas del día",
)

st.plotly_chart(fig_hoy, use_container_width=True)

st.markdown("### Últimos 7 días por local")

semanal = []

for codigo in LOCALES:
    actual = int(
        semana_df.loc[
            semana_df["Local"] == codigo,
            "Encuestas"
        ].sum()
    )

    previo = int(
        anterior_df.loc[
            anterior_df["Local"] == codigo,
            "Encuestas"
        ].sum()
    )

    semanal.append({
        "Local": codigo,
        "Semana actual": actual,
        "Semana anterior": previo,
        "Variación": actual - previo,
    })

semanal = pd.DataFrame(semanal)

fig_semana = px.bar(
    semanal,
    x="Local",
    y=["Semana actual", "Semana anterior"],
    barmode="group",
    text_auto=True,
    color_discrete_sequence=[
        TERRACOTA, CHOCOLATE
    ],
)

fig_semana.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    yaxis_title="Encuestas",
    legend_title_text="Período",
)

st.plotly_chart(fig_semana, use_container_width=True)


# LECTURA ESTRATEGICA

st.markdown("### Lectura estratégica")

mayor = semanal.loc[
    semanal["Semana actual"].idxmax()
]

menor = semanal.loc[
    semanal["Semana actual"].idxmin()
]

caidas = semanal[
    semanal["Variación"] < 0
]

st.write(
    f"**Mayor participación:** {mayor['Local']} "
    f"con {mayor['Semana actual']} respuestas."
)

st.write(
    f"**Menor participación:** {menor['Local']} "
    f"con {menor['Semana actual']} respuestas."
)

if not caidas.empty:
    st.warning(
        "Locales con descenso semanal: "
        + ", ".join(caidas["Local"].tolist())
    )
else:
    st.success(
        "No se registran caídas frente a los "
        "siete días anteriores."
    )


# NPS ADAPTADO POR ATRIBUTO

st.divider()
st.markdown("## NPS adaptado por atributo")

st.caption(
    "Muy bueno = promotor; Bueno y Regular = pasivos; "
    "Malo y Muy malo = detractores. "
    "Escala de -100 a +100 puntos."
)

st.markdown(
    "🔴 Menos de 60 | 🟡 60 a menos de 80 | 🟢 80 o más"
)

atributos = obtener_atributos(vista)

if not atributos.empty:
    st.plotly_chart(
        grafico_nps(atributos),
        use_container_width=True
    )

    st.info(
        insight_atributos(
            atributos,
            "Resultado seleccionado"
        )
    )
else:
    st.info("Sin atributos válidos para este período.")


# SUBGRAFICOS POR LOCAL

st.markdown("### Diagnóstico de atributos por local")

columnas_locales = st.columns(2)

for i, codigo in enumerate(LOCALES):
    grupo = vista[vista["Local"] == codigo]
    tabla_local = obtener_atributos(grupo)

    with columnas_locales[i % 2\]:
        st.markdown(f"#### Local {codigo}")

        if not tabla_local.empty:
            st.plotly_chart(
                grafico_nps(tabla_local, altura=350),
                use_container_width=True,
                key=f"atributos_{codigo}",
            )

            st.caption(
                insight_atributos(
                    tabla_local, codigo
                )
            )
        else:
            st.info("Sin datos para este local.")


# VOZ DEL CLIENTE

st.divider()
st.markdown("## Voz del cliente")

st.caption(
    "Principales temas identificados en comentarios. "
    "Clasificación preliminar por reglas de texto."
)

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
            .rename_axis("Categoría")
            .reset_index(name="Comentarios")
        )

        fig_insights = px.bar(
            conteos.sort_values("Comentarios"),
            x="Comentarios",
            y="Categoría",
            orientation="h",
            text="Comentarios",
            color_discrete_sequence=[CHOCOLATE],
        )

        fig_insights.update_layout(
            paper_bgcolor=CREMA,
            plot_bgcolor=CREMA,
            yaxis_title="",
        )

        st.plotly_chart(
            fig_insights,
            use_container_width=True
        )

        principal = conteos.iloc[0]

        st.info(
            f"**Insight más frecuente:** "
            f"{principal['Categoría']} "
            f"({principal['Comentarios']} comentarios)."
        )
    else:
        st.info("Sin comentarios clasificables.")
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
        use_container_width=True
    )
else:
    st.info("Sin registros válidos de mozos.")


# ANEXO EVOLUTIVO DIARIO

st.divider()
st.markdown("## Anexo · Evolución diaria")

st.caption(
    "Cantidad de encuestas por fecha y local."
)

if not global_diario.empty:
    fig_diario = px.bar(
        global_diario,
        x="_fecha",
        y="Encuestas",
        color="Local",
        barmode="group",
        text="Encuestas",
        category_orders={"Local": LOCALES},
        color_discrete_map=COLORES_LOCALES,
    )

    fig_diario.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="Fecha",
        yaxis_title="Encuestas",
    )

    st.plotly_chart(
        fig_diario,
        use_container_width=True
    )

st.divider()

st.caption(
    "CALDOS DORIS | Dashboard Ejecutivo Estratégico | "
    "Fuente: OneDrive personal"
)
