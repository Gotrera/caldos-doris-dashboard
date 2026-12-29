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
    return "".join(
        caracter for caracter in texto
        if not unicodedata.combining(caracter)
    ).strip().lower()


def buscar_columna(df, texto):
    objetivo = normalizar(texto)
    return next(
        (columna for columna in df.columns
         if objetivo in normalizar(columna)),
        None
    )


def nps_recomendacion(valores):
    numeros = pd.to_numeric(valores, errors="coerce")
    numeros = numeros[numeros.between(0, 10)]

    if numeros.empty:
        return None

    promotores = (numeros >= 9).sum()
    detractores = (numeros <= 6).sum()

    return round(
        100 * (promotores - detractores) / len(numeros), 1
    )


def nps_atributo(valores):
    respuestas = valores.dropna().map(normalizar)
    validas = respuestas[
        respuestas.isin([
            "muy bueno", "bueno", "regular",
            "malo", "muy malo"
        ])
    ]

    if validas.empty:
        return None

    promotores = (validas == "muy bueno").sum()
    detractores = validas.isin(["malo", "muy malo"]).sum()

    return round(
        100 * (promotores - detractores) / len(validas), 1
    )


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
        return pd.DataFrame(
            columns=["Mozo", "Encuestas"]
        )

    nombres = df[columna].dropna().astype(str).str.strip()
    nombres = nombres[
        nombres.ne("") &
        ~nombres.str.lower().isin([
            "nan", "none", "anonymous"
        ])
    ]

    return (
        nombres.value_counts()
        .rename_axis("Mozo")
        .reset_index(name="Encuestas")
    )


def encuestados_por_dia(df):
    columna_fecha = buscar_columna(
        df, "hora de finalizacion"
    )
    columna_nps = buscar_columna(
        df, "que tan probable"
    )

    if columna_fecha is None:
        return pd.DataFrame(
            columns=["Fecha", "Encuestados", "NPS"]
        )

    datos = df.copy()
    datos["Fecha"] = pd.to_datetime(
        datos[columna_fecha],
        errors="coerce",
        dayfirst=True
    ).dt.date

    datos = datos.dropna(subset=["Fecha"])

    resultados = []

    for fecha, grupo in datos.groupby("Fecha"):
        nps = (
            nps_recomendacion(grupo[columna_nps])
            if columna_nps is not None else None
        )

        resultados.append({
            "Fecha": fecha,
            "Encuestados": len(grupo),
            "NPS": nps
        })

    return pd.DataFrame(
        resultados,
        columns=["Fecha", "Encuestados", "NPS"]
    )


def clasificar_comentario(comentario):
    texto = normalizar(comentario)

    if not texto or texto in ["nan", "none"\]:
        return "Sin comentario"

    categorias = {
        "Tiempo de espera": [
            "demora", "demoro", "lento",
            "espera", "tardaron"
        ],
        "Atencion y servicio": [
            "atencion", "mozo", "mesero",
            "personal", "amabilidad"
        ],
        "Calidad de comida": [
            "sabor", "caldo", "comida",
            "plato", "sazon"
        ],
        "Limpieza y ambiente": [
            "limpieza", "sucio",
            "ambiente", "ruido"
        ],
        "Precio y valor": [
            "precio", "caro", "costoso", "valor"
        ],
        "Felicitacion general": [
            "excelente", "todo muy bueno",
            "muy rico", "delicioso", "recomendado"
        ],
    }

    for categoria, palabras in categorias.items():
        if any(palabra in texto for palabra in palabras):
            return categoria

    return "Otros comentarios"


def resumen_comentarios(df):
    columna = buscar_columna(
        df, "principal razon de la calificacion"
    )

    if columna is None:
        return pd.DataFrame(
            columns=["Insight", "Comentarios"]
        )

    categorias = df[columna].map(clasificar_comentario)
    categorias = categorias[
        categorias != "Sin comentario"
    ]

    return (
        categorias.value_counts()
        .rename_axis("Insight")
        .reset_index(name="Comentarios")
    )
