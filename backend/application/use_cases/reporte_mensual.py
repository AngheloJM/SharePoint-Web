"""Reporte de gestiones de baja (Lista 1 + Lista 2) para un mes o un rango de fechas.

Una gestión cuenta en el período según su FECHA DE GESTIÓN, en hora de Bolivia (UTC-4):
  1. Fecha y Hora Fin Ejecución Baja_RPA (la puso el RPA al terminar), si no
  2. Fecha y Hora Observación Baja_RPA, si no
  3. Modified (gestiones marcadas a mano: dashboard, carga masiva, SharePoint).
Los INGRESOS del período se cuentan por fecha de creación.

construir_reporte() es pura (sin red ni Excel) para poder probarla; el caso de uso solo
trae los datos de SharePoint y la llama.
"""
import calendar
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from application.use_cases.motivos_observacion import ESTADOS_CON_MOTIVO, ETIQUETAS, clasificar
from domain.entities.sharepoint_item import SharePointItem
from domain.ports.sharepoint_reader import SharePointReader

# Bolivia no usa horario de verano: offset fijo.
TZ_BOLIVIA = timezone(timedelta(hours=-4))

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]

ESTADOS = ["Baja Procesada", "Baja Observada", "Baja Desestimada", "Baja Realizada por Otro Canal"]

# Nombres internos de columnas por lista (confirmados contra Graph /columns).
CAMPOS = {
    "gestion_baja": {
        "lista": "Lista 1 - Gestión Baja",
        "linea": "nLineaCodigoHogar",
        "estado": "eBajaRealizada",
        "tipo": "eTipoBaja",
        "deuda": "eDeudaPendiente",
        "inicio": "FechayHoraEjecuci_x00f3_nBaja_RP",
        "fin": "Fecha_x0020_y_x0020_Hora_x0020_F",
        "select_extra": "eServicio,eTipoGestion,sOTRS",
    },
    "migracion_post_pre": {
        "lista": "Lista 2 - Migración Post a Pre",
        "linea": "Title",
        "estado": "BajaRealizada",
        "tipo": "TipodeBaja",
        "deuda": "DeudaPendiente",
        "inicio": "FechayHoraEjecuci_x00f3_nBaja_RP",
        "fin": "FechayHoraFinEjecuci_x00f3_nBaja",
        "select_extra": "eTipoNegocio",
    },
}
CAMPO_OBSERVACION_RPA = "Fecha_x0020_y_x0020_Hora_x0020_O"


def _fecha(valor: Any) -> Optional[datetime]:
    """ISO de Graph ('2026-11-04T15:20:00Z') → datetime naive en hora de Bolivia."""
    if not valor:
        return None
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ_BOLIVIA).replace(tzinfo=None)


def _texto(valor: Any) -> str:
    s = "" if valor is None else str(valor).strip()
    return s[:-2] if s.endswith(".0") else s


def normalizar(item: SharePointItem) -> Dict[str, Any]:
    """Lleva un item de cualquiera de las dos listas a un registro común."""
    c = CAMPOS[item.source_list]
    f = item.raw_fields
    if item.source_list == "gestion_baja":
        negocio = "B2B" if "B2B" in str(f.get("eServicio") or "") else "B2C"
        es_ingreso = f.get("eTipoGestion") == "Se deriva para Baja"
    else:
        negocio = _texto(f.get("eTipoNegocio")) or "B2C"
        es_ingreso = True

    creado = _fecha(f.get("Created"))
    inicio = _fecha(f.get(c["inicio"]))
    fin = _fecha(f.get(c["fin"]))
    observ_rpa = _fecha(f.get(CAMPO_OBSERVACION_RPA))
    fecha_gestion = fin or observ_rpa or _fecha(f.get("Modified"))
    if fin:
        origen = "RPA (fin ejecución)"
    elif observ_rpa:
        origen = "RPA (observación)"
    else:
        origen = "Manual (última modificación)"

    duracion = (fin - inicio).total_seconds() / 60 if (fin and inicio and fin >= inicio) else None
    espera = (inicio - creado).total_seconds() / 3600 if (inicio and creado and inicio >= creado) else None

    return {
        "ID": item.id,
        "Lista": c["lista"],
        "Línea": _texto(f.get(c["linea"])),
        "Baja Realizada": _texto(f.get(c["estado"])),
        "Tipo de Baja": _texto(f.get(c["tipo"])) or "(sin tipo)",
        "Negocio": negocio,
        "Deuda Pendiente": _texto(f.get(c["deuda"])),
        "Observaciones": _texto(f.get("Observaciones")),
        "Creado": creado,
        "Inicio Ejecución RPA": inicio,
        "Fin Ejecución RPA": fin,
        "Fecha Gestión": fecha_gestion,
        "Origen Fecha Gestión": origen,
        "Duración RPA (min)": round(duracion, 2) if duracion is not None else None,
        "Espera hasta RPA (h)": round(espera, 2) if espera is not None else None,
        "_ingreso": es_ingreso,
    }


MAX_DIAS_RANGO = 366


def rango_de_mes(anio: int, mes: int) -> tuple:
    """Primer y último día del mes."""
    return date(anio, mes, 1), date(anio, mes, calendar.monthrange(anio, mes)[1])


def _en_rango(serie: pd.Series, desde: date, hasta: date) -> pd.Series:
    """Fechas (hora Bolivia) dentro de [desde, hasta], ambos días incluidos."""
    s = pd.to_datetime(serie)
    return (s >= pd.Timestamp(desde)) & (s < pd.Timestamp(hasta) + pd.Timedelta(days=1))


def _con_total(df: pd.DataFrame, etiqueta_col: str) -> pd.DataFrame:
    total = df.select_dtypes("number").sum()
    fila = {c: total.get(c, "") for c in df.columns}
    fila[etiqueta_col] = "Total general"
    out = pd.concat([df, pd.DataFrame([fila])], ignore_index=True)
    # Conteos enteros (crosstab/count) no deben salir como 3502.0 tras el concat.
    for col in df.select_dtypes("integer").columns:
        out[col] = out[col].astype("Int64")
    return out


def construir_reporte(registros: List[Dict[str, Any]], desde: date, hasta: date) -> Dict[str, pd.DataFrame]:
    """Devuelve las hojas del reporte (nombre → DataFrame), en orden."""
    df = pd.DataFrame(registros)
    if df.empty:
        df = pd.DataFrame(columns=["ID", "Lista", "Línea", "Baja Realizada", "Tipo de Baja", "Negocio",
                                   "Deuda Pendiente", "Observaciones", "Creado", "Inicio Ejecución RPA",
                                   "Fin Ejecución RPA", "Fecha Gestión", "Origen Fecha Gestión",
                                   "Duración RPA (min)", "Espera hasta RPA (h)", "_ingreso"])

    gest = df[(df["Baja Realizada"] != "") & _en_rango(df["Fecha Gestión"], desde, hasta)].copy()
    ingr = df[df["_ingreso"].astype(bool) & _en_rango(df["Creado"], desde, hasta)].copy()
    hojas: Dict[str, pd.DataFrame] = {}

    # 1. Resumen por estado
    total = len(gest)
    res = (gest.groupby("Baja Realizada")
           .agg(Cantidad=("ID", "count"), **{"Duración promedio RPA (min)": ("Duración RPA (min)", "mean")})
           .reindex([e for e in ESTADOS if e in set(gest["Baja Realizada"])] +
                    sorted(set(gest["Baja Realizada"]) - set(ESTADOS)))
           .reset_index())
    res.insert(2, "%", res["Cantidad"] / total if total else 0)
    res = _con_total(res, "Baja Realizada")
    if total:
        res.loc[res.index[-1], "Duración promedio RPA (min)"] = gest["Duración RPA (min)"].mean()
    hojas["Resumen"] = res

    # 2. Estado por lista, tipo de baja y negocio (como la tabla dinámica de los ejemplos)
    det = (gest.groupby(["Lista", "Tipo de Baja", "Negocio", "Baja Realizada"])
           .agg(Cantidad=("ID", "count"), **{"Duración promedio RPA (min)": ("Duración RPA (min)", "mean")})
           .reset_index())
    det.insert(5, "%", det["Cantidad"] / total if total else 0)
    hojas["Por lista y tipo"] = _con_total(det, "Lista")

    # 3. Por día de gestión × estado
    if total:
        gest["Día"] = pd.to_datetime(gest["Fecha Gestión"]).dt.date
        dia = pd.crosstab(gest["Día"], gest["Baja Realizada"])
        dia = dia.reindex(columns=[e for e in ESTADOS if e in dia.columns] +
                          sorted(set(dia.columns) - set(ESTADOS)))
        dia["Total"] = dia.sum(axis=1)
        horas = gest.groupby("Día")["Duración RPA (min)"].sum() / 60
        dia["Horas de ejecución RPA"] = horas.round(2)
        dia = dia.reset_index()
        dia["Día"] = dia["Día"].astype(str)
        hojas["Por día"] = _con_total(dia, "Día")
    else:
        hojas["Por día"] = pd.DataFrame(columns=["Día", "Total"])

    # 4. Motivos y observaciones (Observadas y Desestimadas)
    obs = gest[gest["Baja Realizada"].isin(ESTADOS_CON_MOTIVO)].copy()
    obs["Motivo"] = obs["Observaciones"].map(lambda t: ETIQUETAS[clasificar(t)])
    if len(obs):
        mot = pd.crosstab([obs["Baja Realizada"], obs["Motivo"]], obs["Lista"])
        mot["Total"] = mot.sum(axis=1)
        por_estado = mot.groupby(level=0)["Total"].transform("sum")
        mot["% del estado"] = (100 * mot["Total"] / por_estado).round(1)
        mot = mot.reset_index().sort_values(["Baja Realizada", "Total"], ascending=[True, False])
        mot.columns.name = None
        hojas["Motivos"] = _con_total(mot.drop(columns=["% del estado"]), "Baja Realizada").assign(
            **{"% del estado": list(mot["% del estado"]) + [""]})
    else:
        hojas["Motivos"] = pd.DataFrame(columns=["Baja Realizada", "Motivo", "Total", "% del estado"])
    obs["Observaciones"] = obs["Observaciones"].replace("", "(sin observación)")
    obs_t = (obs.groupby(["Baja Realizada", "Motivo", "Observaciones"]).size()
             .reset_index(name="Cantidad")
             .sort_values(["Baja Realizada", "Cantidad"], ascending=[True, False]))
    hojas["Observaciones"] = _con_total(obs_t, "Baja Realizada")

    # 5. Ingresos del período (por fecha de creación) y su situación actual
    if len(ingr):
        ingr["Día"] = pd.to_datetime(ingr["Creado"]).dt.date.astype(str)
        ingr["Situación actual"] = ingr["Baja Realizada"].replace("", "Pendiente")
        ing = pd.crosstab([ingr["Día"], ingr["Lista"]], ingr["Situación actual"])
        ing["Total ingresos"] = ing.sum(axis=1)
        espera = ingr.groupby(["Día", "Lista"])["Espera hasta RPA (h)"].mean()
        ing["Espera promedio hasta RPA (h)"] = espera.round(2)
        hojas["Ingresos"] = _con_total(ing.reset_index(), "Día")
    else:
        hojas["Ingresos"] = pd.DataFrame(columns=["Día", "Lista", "Total ingresos"])

    # 6. Detalle de gestiones del período
    detalle = gest.drop(columns=["_ingreso", "Día"], errors="ignore").sort_values("Fecha Gestión")
    con_motivo = detalle["Baja Realizada"].isin(ESTADOS_CON_MOTIVO)
    detalle.insert(detalle.columns.get_loc("Observaciones"), "Motivo",
                   detalle["Observaciones"].map(lambda t: ETIQUETAS[clasificar(t)]).where(con_motivo, ""))
    hojas["Detalle gestiones"] = detalle.reset_index(drop=True)
    return hojas


class ReporteMensualUseCase:
    def __init__(self, reader: SharePointReader):
        self.reader = reader

    def execute(self, anio: int, mes: int) -> Dict[str, pd.DataFrame]:
        if not (1 <= mes <= 12) or not (2020 <= anio <= 2100):
            raise ValueError("Mes o año inválido.")
        return self.execute_rango(*rango_de_mes(anio, mes))

    def execute_rango(self, desde: date, hasta: date) -> Dict[str, pd.DataFrame]:
        if desde > hasta:
            raise ValueError("La fecha 'desde' no puede ser posterior a 'hasta'.")
        if (hasta - desde).days >= MAX_DIAS_RANGO:
            raise ValueError(f"El rango no puede superar {MAX_DIAS_RANGO} días.")
        # Todo lo gestionado o creado en el rango tiene Modified >= su primer día.
        # Se pide desde un día antes para no perder nada por la diferencia horaria.
        inicio = (desde - timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
        filtro = f"fields/Modified ge '{inicio}'"

        registros: List[Dict[str, Any]] = []
        for env, fuente in (("SP_LIST_ID", "gestion_baja"), ("SP_LIST_ID_2", "migracion_post_pre")):
            list_id = os.getenv(env)
            if not list_id:
                continue
            c = CAMPOS[fuente]
            select = ",".join([c["linea"], c["estado"], c["tipo"], c["deuda"], c["inicio"], c["fin"],
                               CAMPO_OBSERVACION_RPA, "Observaciones", "Created", "Modified",
                               c["select_extra"]])
            items = self.reader.get_items(list_id, fuente, filter_query=filtro,
                                          select_query=select, max_items=500_000)
            registros.extend(normalizar(i) for i in items)
        return construir_reporte(registros, desde, hasta)
