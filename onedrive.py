import io
import requests
import pandas as pd

BASE_URL = "https://graph.microsoft.com/v1.0"
LOCALES = ["L1", "L3", "L4", "L5"]


def consultar(url, token):
    respuesta = requests.get(
        url,
        headers={
            "Authorization": "Bearer " + token
        },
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
