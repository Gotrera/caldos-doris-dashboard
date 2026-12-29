import unicodedata
import pandas as pd

LOCALES = ["L1", "L3", "L4", "L5"]

ATRIBUTOS = {
    "Calidad y sabor": "Calidad y sabor de los platos",
    "Amabilidad": "Amabilidad del personal",
    "Limpieza": "Limpieza del restaurante",
    "Ambiente": "Ambiente del restaurante",
    "Presentacion": "Presentación de los platos",
    "Calidad-precio": "Relación calidad",
    "Pago y despedida": "Tiempo para pagar y despedida",
    "Rapidez": "Rapidez en la atención",
}


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    caracteres = [
        c for c in texto
        if not unicodedata.combining(c)
    ]
    return "".join(caracteres).strip().lower()


def buscar_columna(df, texto):
    objetivo = normalizar(texto)
    for columna in df.columns:
        if objetivo in normalizar(columna):
            return columna
    return None


def nps_recomendacion(valores):
    numeros = pd.to_numeric(valores, errors="coerce")
    numeros = numeros[numeros.between(0, 10)]

    if numeros.empty:
        return None

    promotores = (numeros >= 9).sum()
    detractores = (numeros <= 6).sum()

    resultado = 100 * (promotores - detractores) / len(numeros)
    return round(resultado, 1)


def nps_atributo(valores):
    respuestas = valores.dropna().map(normalizar)
    opciones = ("muy bueno", "bueno", "regular", "malo", "muy malo")
    validas = respuestas[respuestas.isin(opciones)]

    if validas.empty:
        return None

    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(("malo", "muy malo")).sum()

    resultado = 100 * (promotores - detractores) / len(validas)
    return round(resultado, 1)


def resumen_nps(df):
    columna = buscar_columna(df, "que tan probable")
    if columna is None:
        return None
    return nps_recomendacion(df[columna])


def resumen_atributos(df):
    resultados = []

    for nombre, busqueda in ATRIBUTOS.items():
        columna = buscar_columna(df, busqueda)
        if columna is not None:
            resultados.append({
                "Atributo": nombre,
                "NPS adaptado": nps_atributo(df[columna])
            })

    return pd.DataFrame(
        resultados,
        columns=["Atributo", "NPS adaptado"]
    )


def ranking_mozos(df):
    columna = buscar_columna(df, "nombre del mesero")

    if columna is None:
        return pd.DataFrame(columns=["Mozo", "Encuestas"])

    nombres = df[columna].dropna().astype(str).str.strip()
    excluidos = ("nan", "none", "anonymous")

    nombres = nombres[nombres.ne("")]
    nombres = nombres[
        ~nombres.str.lower().isin(excluidos)
    ]

    resultado = (
        nombres.value_counts()
        .rename_axis("Mozo")
        .reset_index(name="Encuestas")
    )
    return resultado


def encuestados_por_dia(df):
    columna_fecha = buscar_columna(df, "hora de finalizacion")
    columna_nps = buscar_columna(df, "que tan probable")

    columnas = ["Fecha", "Encuestados", "NPS"]

    if columna_fecha is None:
        return pd.DataFrame(columns=columnas)

    datos = df.copy()
    datos["Fecha"] = pd.to_datetime(
        datos[columna_fecha],
        errors="coerce",
        dayfirst=True
    ).dt.date

    datos = datos.dropna(subset=["Fecha"])
    resultados = []

    for fecha, grupo in datos.groupby("Fecha"):
        nps = None
        if columna_nps is not None:
            nps = nps_recomendacion(grupo[columna_nps])

        resultados.append({
            "Fecha": fecha,
            "Encuestados": len(grupo),
            "NPS": nps
        })

    return pd.DataFrame(resultados, columns=columnas)


def clasificar_comentario(comentario):
    texto = normalizar(comentario)

    if texto == "":
        return "Sin comentario"

    if texto == "nan" or texto == "none":
        return "Sin comentario"

    categorias = {
        "Tiempo de espera": (
            "demora", "demoro", "lento", "espera", "tardaron"
        ),
        "Atencion y servicio": (
            "atencion", "mozo", "mesero", "personal", "amabilidad"
        ),
        "Calidad de comida": (
            "sabor", "caldo", "comida", "plato", "sazon"
        ),
        "Limpieza y ambiente": (
            "limpieza", "sucio", "ambiente", "ruido"
        ),
        "Precio y valor": (
            "precio", "caro", "costoso", "valor"
        ),
        "Felicitacion general": (
            "excelente", "todo muy bueno", "muy rico",
            "delicioso", "recomendado"
        ),
    }

    for categoria, palabras in categorias.items():
        for palabra in palabras:
            if palabra in texto:
                return categoria

    return "Otros comentarios"


def resumen_comentarios(df):
    columna = buscar_columna(
        df, "principal razon de la calificacion"
    )

    columnas = ["Insight", "Comentarios"]

    if columna is None:
        return pd.DataFrame(columns=columnas)

    categorias = df[columna].map(clasificar_comentario)
    categorias = categorias[categorias != "Sin comentario"]

    resultado = (
        categorias.value_counts()
        .rename_axis("Insight")
        .reset_index(name="Comentarios")
    )

    return resultado
