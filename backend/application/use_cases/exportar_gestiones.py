"""Exporta a Excel las gestiones que el usuario tiene filtradas en la tabla del dashboard.

El frontend envía las filas ya filtradas (lo mismo que ve en pantalla); aquí solo se
normalizan, se arma un resumen y se devuelven las hojas para el escritor de Excel.
"""
from typing import Any, Dict, List

import pandas as pd

from application.use_cases.reporte_mensual import _con_total
from application.use_cases.reporte_mensual import _fecha as fecha_bolivia

MAX_FILAS = 100_000

# clave enviada por el frontend → encabezado de la columna en el Excel (en este orden)
COLUMNAS = {
    "id": "ID",
    "lista": "Lista",
    "linea": "Línea",
    "creado": "Creado",
    "estado": "Estado",
    "baja_realizada": "Baja Realizada",
    "tipo_baja": "Tipo de Baja",
    "negocio": "Negocio",
    "deuda": "Deuda Pendiente",
    "observaciones": "Observaciones",
    "otrs": "OTRS",
    "fin_rpa": "Fin Ejecución RPA",
}
COLUMNAS_FECHA = ("creado", "fin_rpa")


def construir_exportacion(filas: List[Dict[str, Any]], filtros: str = "") -> Dict[str, pd.DataFrame]:
    if len(filas) > MAX_FILAS:
        raise ValueError(f"Se pueden exportar como máximo {MAX_FILAS:,} filas.")

    df = pd.DataFrame([{c: f.get(c) for c in COLUMNAS} for f in filas], columns=list(COLUMNAS))
    for c in COLUMNAS_FECHA:  # ISO UTC de Graph → fecha real de Excel en hora de Bolivia
        df[c] = pd.to_datetime(df[c].map(fecha_bolivia), errors="coerce")
    for c in set(COLUMNAS) - set(COLUMNAS_FECHA):
        df[c] = df[c].fillna("").astype(str).str.strip()
    df = df.rename(columns=COLUMNAS)

    if len(df):
        resumen = pd.crosstab(df["Lista"], df["Baja Realizada"].replace("", "(sin estado)"))
        resumen["Total"] = resumen.sum(axis=1)
        resumen = _con_total(resumen.reset_index(), "Lista")
    else:
        resumen = pd.DataFrame(columns=["Lista", "Total"])
    filtro_df = pd.DataFrame({"Filtros aplicados": [filtros or "(sin filtros)"], "Filas": [len(df)]})

    return {"Gestiones": df, "Resumen": resumen, "Filtros": filtro_df}
