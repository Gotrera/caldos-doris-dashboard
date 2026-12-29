def calcular_turno_y_fecha(local, fecha_hora):
    fecha = pd.to_datetime(
        fecha_hora, errors="coerce", dayfirst=True
    )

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
        return "Noche", (
            fecha - pd.Timedelta(days=1)
        ).date()

    return "Fuera de turno", fecha.date()
