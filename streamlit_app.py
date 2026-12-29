def asignar_turno(local, fecha_hora):
    if local not in ("L1", "L5"):
        return "General"

    if pd.isna(fecha_hora):
        return "Sin hora"

    minutos = fecha_hora.hour * 60 + fecha_hora.minute

    if 480 <= minutos <= 810:
        return "Mañana"

    if minutos >= 1080 or minutos <= 60:
        return "Noche"

    return "Fuera de turno"
