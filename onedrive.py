import io
import requests
import pandas as pd

BASE_URL = "https://graph.microsoft.com/v1.0"
LOCALES = ["L1", "L3", "L4", "L5"]


def consultar(url, token):
    respuesta = requests.get(
        url,
        headers={"Authorization": "Bearer " + token},
        timeout=90
    )
    respuesta.raise_for_status()
    return respuesta


def listar_archivos(token):
    url = BASE_URL + "/me/drive/root/children"
    archivos = []

    while url:
        respuesta = consultar(url, token)
        datos = respuesta.json()
        archivos.extend(datos.get("value", []))
        url = datos.get("@odata.nextLink")

    return archivos


def leer_excel(archivo_id, token):
    url = (
        BASE_URL + "/me/drive/items/"
        + archivo_id + "/content"
    )

    respuesta = consultar(url, token)

    return pd.read_excel(
        io.BytesIO(respuesta.content),
        sheet_name=None,
        engine="openpyxl"
    )


def consolidar_encuestas(token):
    archivos = listar_archivos(token)
    resultados = []
    estado = {}

    for local in LOCALES:
        encontrados = [
            archivo for archivo in archivos
            if archivo.get("name", "").lower().startswith(
                local.lower() + "_"
            )
            and archivo.get("name", "").lower().endswith(".xlsx")
            and "satisfacci" in archivo.get("name", "").lower()
        ]

        if not encontrados:
            estado[local] = "Archivo no encontrado"
            continue

        archivo = encontrados[0]
        hojas = leer_excel(archivo["id"], token)

        if "Sheet1" in hojas:
            datos = hojas["Sheet1"]
        else:
            datos = next(iter(hojas.values()))

        datos["Local"] = local
        resultados.append(datos)
        estado[local] = f"{len(datos)} respuestas leidas"

    if not resultados:
        return pd.DataFrame(), estado

    consolidado = pd.concat(
        resultados,
        ignore_index=True,
        sort=False
    )

    return consolidado, estado
