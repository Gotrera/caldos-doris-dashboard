@@ -1,6 +1,7 @@

from datetime import datetime, timedelta
from datetime import datetime
from zoneinfo import ZoneInfo
import re
import unicodedata

import pandas as pd
@@ -42,7 +43,7 @@
    "Rapidez": "Rapidez en la atención"
}

COLORES_ESTADO = {
SEMAFORO = {
    "Rojo": "#DC2626",
    "Amarillo": "#EAB308",
    "Verde": "#16A34A"
@@ -69,87 +70,102 @@
    background-color: #F1E4D2;
}
div[data-testid="stMetric"] {
    background-color: white;
    background: white;
    border-top: 4px solid #C76A3B;
    padding: 16px;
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
    return "".join(
        caracter for caracter in texto
        if not unicodedata.combining(caracter)
    ).strip().lower()
    texto = "".join(
        c for c in texto if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", texto.lower()).strip()


def calcular_nps_atributo(serie):
def nps_atributo(serie):
    respuestas = serie.dropna().map(normalizar)
    opciones = (
        "muy bueno", "bueno", "regular", "malo", "muy malo"
    )
    validas = respuestas[respuestas.isin(opciones)]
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

    resultado = 100 * (promotores - detractores) / len(validas)
    return round(float(resultado), 1)
    return round(
        100 * (promotores - detractores) / len(validas), 1
    )


def semaforo(valor):
def estado(valor):
    if valor < 60:
        return "Rojo"
    if valor < 80:
        return "Amarillo"
    return "Verde"


def obtener_atributos(datos):
def obtener_atributos(df):
    filas = []

    for nombre, busqueda in ATRIBUTOS.items():
        columna = buscar_columna(datos, busqueda)
        columna = buscar_columna(df, busqueda)

        if columna is not None:
            valor = calcular_nps_atributo(datos[columna])
            valor = nps_atributo(df[columna])

            if valor is not None:
                filas.append({
                    "Atributo": nombre,
                    "NPS": valor,
                    "Estado": semaforo(valor)
                    "Estado": estado(valor)
                })

    return pd.DataFrame(
        filas,
        columns=["Atributo", "NPS", "Estado"]
        filas, columns=["Atributo", "NPS", "Estado"]
    )


def grafico_atributos(tabla, altura=430):
    orden = tabla.sort_values("NPS", ascending=True)

    minimo = -105 if (orden["NPS"] < 0).any() else 0
def grafico_atributos(tabla, altura=440):
    tabla = tabla.sort_values("NPS")
    minimo = -105 if (tabla["NPS"] < 0).any() else 0

    fig = px.bar(
        orden,
        tabla,
        x="NPS",
        y="Atributo",
        color="Estado",
        orientation="h",
        color="Estado",
        text="NPS",
        range_x=[minimo, 105],
        color_discrete_map=COLORES_ESTADO
        color_discrete_map=SEMAFORO
    )

    fig.update_traces(
@@ -162,103 +178,121 @@ def grafico_atributos(tabla, altura=430):
        height=altura,
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA,
        xaxis_title="NPS adaptado (puntos)",
        xaxis_title="NPS adaptado",
        yaxis_title="",
        legend_title_text="Estado",
        margin=dict(l=10, r=45, t=15, b=30)
    )

    return fig


def insight_atributos(tabla, nombre_local):
def lectura_atributos(tabla, local):
    if tabla.empty:
        return "Sin respuestas suficientes."
        return "Sin datos suficientes."

    mejor = tabla.loc[tabla["NPS"].idxmax()]
    menor = tabla.loc[tabla["NPS"].idxmin()]
    peor = tabla.loc[tabla["NPS"].idxmin()]
    criticos = tabla[tabla["NPS"] < 60]

    nombre_mejor = mejor["Atributo"]
    fortaleza = mejor["Atributo"]
    prioridad = peor["Atributo"]
    valor_mejor = float(mejor["NPS"])
    nombre_menor = menor["Atributo"]
    valor_menor = float(menor["NPS"])

    mensaje = (
        f"**{nombre_local}:** Fortaleza en "
        f"{nombre_mejor} ({valor_mejor:.1f}). "
        f"Prioridad en {nombre_menor} "
        f"({valor_menor:.1f})."
    valor_peor = float(peor["NPS"])

    return (
        f"{local}: Fortaleza en {fortaleza} "
        f"({valor_mejor:.1f}). "
        f"Prioridad en {prioridad} "
        f"({valor_peor:.1f}). "
        f"{len(criticos)} atributos críticos."
    )

    if not criticos.empty:
        mensaje += (
            f" {len(criticos)} atributos por debajo "
            "de 60 puntos."
        )

    return mensaje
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

    if texto in ("", "nan", "none"):
    if texto in ("", "nan", "none", "sin comentario"):
        return None

    reglas = [
        ("Queja", "Demora", [
            "mucha demora", "demasiada espera",
            "tardaron", "muy lento", "demoro"
        ]),
        ("Queja", "Atención", [
            "mala atencion", "mal servicio",
            "descortes", "pesima atencion"
        ]),
        ("Queja", "Comida", [
            "comida fria", "sin sabor",
            "insipido", "muy salado", "mal sabor"
        ]),
        ("Queja", "Limpieza", [
            "sucio", "sucia", "falta de limpieza"
        ]),
        ("Queja", "Precio", [
            "muy caro", "precio elevado", "demasiado caro"
        ]),
        ("Sugerencia", "Mejora del servicio", [
            "deberian", "sugiero", "podrian mejorar",
            "seria bueno", "me gustaria"
        ]),
        ("Felicitación", "Comida", [
            "delicioso", "muy rico",
            "excelente sabor", "buena comida"
        ]),
        ("Felicitación", "Atención", [
            "buena atencion", "excelente atencion",
            "buen servicio", "muy amable"
        ]),
        ("Felicitación", "Experiencia general", [
            "excelente", "recomendado",
            "todo muy bueno", "muy buena experiencia"
        ])
    ]

    coincidencias = []
    encontrados = []

    for tipo, insight, palabras in reglas:
    for tipo, tema, palabras in REGLAS:
        if any(palabra in texto for palabra in palabras):
            coincidencias.append((tipo, insight))
            encontrados.append((tipo, tema))

    tipos = set(item[0] for item in coincidencias)
    tipos = set(item[0] for item in encontrados)

    if "Queja" in tipos and "Felicitación" in tipos:
        return "Mixto | Felicitación y queja"
        return "Mixto | Elogio y queja"

    if coincidencias:
        tipo, insight = coincidencias[0]
        return tipo + " | " + insight
    if encontrados:
        tipo, tema = encontrados[0]
        return tipo + " | " + tema

    return "Por revisar | Otro comentario"
    return "Sin clasificar | Revisión necesaria"


@st.cache_data(ttl=3600, show_spinner=False)
@@ -269,21 +303,22 @@ def cargar_encuestas():

# ENCABEZADO

st.caption("CALDOS DORIS / INTELIGENCIA COMERCIAL")
st.title("La experiencia que nos distingue.")
st.write("Dashboard Ejecutivo Estratégico de Experiencia del Cliente")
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
    st.error(
        "No fue posible consultar OneDrive. "
        "Revisa la autorización de Microsoft."
    )
    st.error("No fue posible consultar OneDrive.")
    st.stop()

if base.empty:
    st.warning("OneDrive no devolvió encuestas.")
    st.warning("No se encontraron encuestas.")
    st.stop()

base = base.copy()
@@ -301,21 +336,8 @@ def cargar_encuestas():
).dt.date

hoy = datetime.now(ZoneInfo("America/Lima")).date()
inicio_semana = hoy - timedelta(days=6)
inicio_anterior = hoy - timedelta(days=13)
fin_anterior = hoy - timedelta(days=7)

# Base completa para indicadores diarios y semanales

global_diario = (
    base.dropna(subset=["_fecha"])
    .groupby(["_fecha", "Local"])
    .size()
    .reset_index(name="Encuestas")
)


# FILTROS LATERALES
# FILTROS

st.sidebar.markdown("## Filtros ejecutivos")

@@ -325,20 +347,17 @@ def cargar_encuestas():
)

fechas = base["_fecha"].dropna()

anios = sorted(
    set(fecha.year for fecha in fechas),
    reverse=True
)

anio = st.sidebar.selectbox(
    "Año",
    ["Todos los años"] + anios
    "Año", ["Todos los años"] + anios
)

mes = st.sidebar.selectbox(
    "Mes",
    ["Todos los meses"] + list(MESES.values())
    "Mes", ["Todos los meses"] + list(MESES.values())
)

vista = base.copy()
@@ -349,8 +368,7 @@ def cargar_encuestas():
if anio != "Todos los años":
    vista = vista[
        vista["_fecha"].map(
            lambda fecha: pd.notna(fecha)
            and fecha.year == anio
            lambda f: pd.notna(f) and f.year == anio
        )
    ]

@@ -362,174 +380,77 @@ def cargar_encuestas():

    vista = vista[
        vista["_fecha"].map(
            lambda fecha: pd.notna(fecha)
            and fecha.month == numero_mes
            lambda f: pd.notna(f) and f.month == numero_mes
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
    global_diario["_fecha"].between(inicio_semana, hoy)
]

anterior_df = global_diario[
    global_diario["_fecha"].between(
        inicio_anterior, fin_anterior
    )
]

total_hoy = int(hoy_df["Encuestas"].sum())
total_semana = int(semana_df["Encuestas"].sum())
total_anterior = int(anterior_df["Encuestas"].sum())
# NPS PRINCIPAL

nps = resumen_nps(vista) if not vista.empty else None
st.markdown("## NPS de recomendación")

st.markdown("## Resumen ejecutivo")
nps_general = resumen_nps(vista) if not vista.empty else None

c1, c2, c3, c4 = st.columns(4)
c1, c2 = st.columns(2)

c1.metric(
    "NPS de recomendación",
    f"{nps:+.1f}" if nps is not None else "Sin datos"
    "NPS principal",
    f"{nps_general:+.1f}" if nps_general is not None else "Sin datos"
)
c2.metric("Encuestas hoy", total_hoy)
c3.metric(
    "Últimos 7 días",
    total_semana,
    delta=f"{total_semana - total_anterior:+d} vs. anterior"
)
c4.metric("Locales", len(LOCALES))


# PARTICIPACION DE HOY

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
        )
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
    category_orders={"Local": LOCALES}
c2.metric(
    "Encuestas acumuladas del período",
    len(vista)
)

fig_hoy.update_traces(textposition="outside")
st.markdown("### NPS por local")

fig_hoy.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    showlegend=False,
    yaxis_title="Respuestas del día"
)

st.plotly_chart(fig_hoy, use_container_width=True)
nps_locales = []

for codigo in LOCALES:
    grupo = vista[vista["Local"] == codigo]

# ULTIMOS SIETE DIAS
    if not grupo.empty:
        valor = resumen_nps(grupo)

st.markdown("### Últimos 7 días por local")
        if valor is not None:
            nps_locales.append({
                "Local": codigo,
                "NPS": valor
            })

filas_semana = []
if nps_locales:
    tabla_nps = pd.DataFrame(nps_locales)

for codigo in LOCALES:
    actual = int(
        semana_df.loc[
            semana_df["Local"] == codigo,
            "Encuestas"
        ].sum()
    fig_nps = px.bar(
        tabla_nps,
        x="Local",
        y="NPS",
        text="NPS",
        range_y=[-100, 100],
        color_discrete_sequence=[TERRACOTA]
    )

    previo = int(
        anterior_df.loc[
            anterior_df["Local"] == codigo,
            "Encuestas"
        ].sum()
    fig_nps.update_layout(
        paper_bgcolor=CREMA,
        plot_bgcolor=CREMA
    )

    filas_semana.append({
        "Local": codigo,
        "Semana actual": actual,
        "Semana anterior": previo,
        "Variación": actual - previo
    })

semanal = pd.DataFrame(filas_semana)

fig_semana = px.bar(
    semanal,
    x="Local",
    y=["Semana actual", "Semana anterior"],
    barmode="group",
    text_auto=True,
    color_discrete_sequence=[TERRACOTA, MARRON]
)

fig_semana.update_layout(
    paper_bgcolor=CREMA,
    plot_bgcolor=CREMA,
    yaxis_title="Encuestas",
    legend_title_text="Período"
)

st.plotly_chart(fig_semana, use_container_width=True)


# LECTURA ESTRATEGICA
    st.plotly_chart(fig_nps, use_container_width=True)

st.markdown("### Lectura estratégica")
# PARTICIPACION DE HOY

mayor = semanal.loc[semanal["Semana actual"].idxmax()]
menor = semanal.loc[semanal["Semana actual"].idxmin()]
caidas = semanal[semanal["Variación"] < 0]
st.markdown("## Encuestados de hoy por local")

st.write(
    f"**Mayor participación:** {mayor['Local']} "
    f"con {mayor['Semana actual']} respuestas."
)
base_hoy = base[base["_fecha"] == hoy]

st.write(
    f"**Menor participación:** {menor['Local']} "
    f"con {menor['Semana actual']} respuestas."
)
columnas = st.columns(4)

if not caidas.empty:
    st.warning(
        "Locales con descenso semanal: "
        + ", ".join(caidas["Local"].tolist())
    )
else:
    st.success(
        "No se registran caídas frente a los "
        "siete días anteriores."
for i, codigo in enumerate(LOCALES):
    cantidad = len(
        base_hoy[base_hoy["Local"] == codigo]
    )

    columnas[i].metric(codigo, cantidad)

# NPS ADAPTADO POR ATRIBUTO

@@ -538,8 +459,7 @@ def cargar_encuestas():

st.caption(
    "Muy bueno = promotor; Bueno y Regular = pasivos; "
    "Malo y Muy malo = detractores. "
    "Escala de -100 a +100 puntos."
    "Malo y Muy malo = detractores."
)

st.markdown(
@@ -555,52 +475,38 @@ def cargar_encuestas():
    )

    st.info(
        insight_atributos(
            atributos,
            "Resultado seleccionado"
        )
        lectura_atributos(atributos, "Resultado general")
    )
else:
    st.info("Sin atributos válidos para este período.")


# DIAGNOSTICO POR LOCAL

st.markdown("### Diagnóstico de atributos por local")
st.markdown("### Diagnóstico por local")

columnas_locales = st.columns(2)

for i, codigo in enumerate(LOCALES):
    grupo = vista[vista["Local"] == codigo]
    tabla_local = obtener_atributos(grupo)
    tabla = obtener_atributos(grupo)

    with columnas_locales[i % 2]:
        st.markdown(f"#### Local {codigo}")
    with columnas_locales[i % 2\]:
        st.markdown("#### " + codigo)

        if not tabla_local.empty:
        if not tabla.empty:
            st.plotly_chart(
                grafico_atributos(tabla_local, altura=350),
                grafico_atributos(tabla, altura=350),
                use_container_width=True,
                key=f"atributos_{codigo}"
                key="grafico_" + codigo
            )

            st.caption(
                insight_atributos(tabla_local, codigo)
                lectura_atributos(tabla, codigo)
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
@@ -615,43 +521,47 @@ def cargar_encuestas():
    if not clasificados.empty:
        conteos = (
            clasificados.value_counts()
            .rename_axis("Categoría")
            .rename_axis("Insight")
            .reset_index(name="Comentarios")
        )

        fig_insights = px.bar(
        fig = px.bar(
            conteos.sort_values("Comentarios"),
            x="Comentarios",
            y="Categoría",
            y="Insight",
            orientation="h",
            text="Comentarios",
            color_discrete_sequence=[MARRON]
        )

        fig_insights.update_layout(
        fig.update_layout(
            paper_bgcolor=CREMA,
            plot_bgcolor=CREMA,
            yaxis_title=""
        )

        st.plotly_chart(
            fig_insights,
            use_container_width=True
        )
        st.plotly_chart(fig, use_container_width=True)

        principal = conteos.iloc[0]

        st.info(
            f"**Insight más frecuente:** "
            f"{principal['Categoría']} "
            f"({principal['Comentarios']} comentarios)."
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
        st.info("Sin comentarios clasificables.")
        st.info("No hay comentarios clasificables.")
else:
    st.info("No se encontró la columna de comentarios.")


# RANKING DE MOZOS

st.divider()
@@ -676,22 +586,22 @@ def cargar_encuestas():
    )

    st.plotly_chart(fig_mozos, use_container_width=True)
else:
    st.info("Sin registros válidos de mozos.")


# ANEXO EVOLUTIVO DIARIO
# ANEXO DIARIO

st.divider()
st.markdown("## Anexo · Evolución diaria")

st.caption(
    "Cantidad de encuestas por fecha y local."
diario = (
    base.dropna(subset=["_fecha"])
    .groupby(["_fecha", "Local"])
    .size()
    .reset_index(name="Encuestas")
)

if not global_diario.empty:
if not diario.empty:
    fig_diario = px.bar(
        global_diario,
        diario,
        x="_fecha",
        y="Encuestas",
        color="Local",
@@ -711,7 +621,6 @@ def cargar_encuestas():
    st.plotly_chart(fig_diario, use_container_width=True)

st.divider()

st.caption(
    "CALDOS DORIS | Dashboard Ejecutivo Estratégico | "
    "Fuente: OneDrive personal"
