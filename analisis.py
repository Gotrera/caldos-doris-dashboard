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
        (c for c in df.columns if objetivo in normalizar(c)),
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
