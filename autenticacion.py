import msal
import streamlit as st

AUTHORITY = "https://login.microsoftonline.com/consumers"
SCOPES = ["Files.Read", "User.Read"]


def obtener_token():
    """
    Intenta obtener un token de OneDrive desde
    una cache de Microsoft almacenada de forma segura.

    No solicita codigos a los visitantes del dashboard.
    """

    if "MS_CLIENT_ID" not in st.secrets:
        raise RuntimeError(
            "Falta configurar MS_CLIENT_ID en Streamlit Secrets."
        )

    if "MS_TOKEN_CACHE" not in st.secrets:
        raise RuntimeError(
            "Falta autorizar OneDrive y configurar la cache segura."
        )

    cache = msal.SerializableTokenCache()
    cache.deserialize(st.secrets["MS_TOKEN_CACHE"])

    app = msal.PublicClientApplication(
        client_id=st.secrets["MS_CLIENT_ID"],
        authority=AUTHORITY,
        token_cache=cache
    )

    cuentas = app.get_accounts()

    if not cuentas:
        raise RuntimeError(
            "No hay una cuenta Microsoft autorizada en la cache."
        )

    resultado = app.acquire_token_silent(
        SCOPES,
        account=cuentas[0]
    )

    if not resultado or "access_token" not in resultado:
        raise RuntimeError(
            "La sesion de OneDrive necesita renovarse."
        )

    return resultado["access_token"]
