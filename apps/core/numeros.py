def formatear_miles(valor):
    """Entero con punto como separador de miles: 12345 -> "12.345"."""
    return f"{int(valor):,}".replace(",", ".")
