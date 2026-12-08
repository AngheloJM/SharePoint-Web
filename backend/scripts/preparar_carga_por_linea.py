"""Prepara un Excel para "Cargar Excel" a partir de un listado que trae NÚMEROS DE LÍNEA
(no IDs de SharePoint), como el reporte de líneas completadas por RPA.

Solo LEE SharePoint: busca cada línea en la Lista 1 (nLineaCodigoHogar) y elige la gestión
que sigue abierta (eBajaRealizada vacío). No escribe nada; la escritura se hace después desde
la app (Cargar Excel → previsualizar → Aplicar).

Entrada (CSV): columnas Linea, Completado (SI/NO), Observacion; OTRS es opcional.
Salida (xlsx): hoja "Carga" con ID, Linea, Estado, OTRS (lista para subir) y hoja "Revisar"
con las líneas que no se pudieron resolver a un único ID.

Uso (desde backend/):
    python -m scripts.preparar_carga_por_linea entrada.csv salida.xlsx
"""
import os
import sys
from typing import Optional, Tuple

import pandas as pd
from dotenv import load_dotenv

from infrastructure.sharepoint.graph_sharepoint_reader import GraphSharePointReader

load_dotenv()


def estado_para(completado: str, observacion: str) -> str:
    """Traduce el reporte RPA al vocabulario de 'Estado' que entiende la carga masiva."""
    c = (completado or "").strip().upper()
    o = (observacion or "").strip().upper()
    if c == "SI":
        return "PROCESADO"
    if "PORTAD" in o or "PORT OUT" in o or "PORTOUT" in o:
        return "LINEA EN PO"  # → Baja Desestimada
    return "PENDIENTE PROCESAR"  # sin escritura: sigue pendiente


def resolver_id(
    reader: GraphSharePointReader, list_id: str, linea: str, sobrescribir_observadas: bool = False
) -> Tuple[Optional[str], str]:
    """Devuelve (id, motivo). id es None si no hay un único candidato abierto.
    Con sobrescribir_observadas, una gestión en "Baja Observada" también cuenta como candidata."""
    items = reader.get_items(
        list_id, "gestion_baja",
        filter_query=f"fields/nLineaCodigoHogar eq '{linea}'",
        max_items=50,
    )
    if not items:
        return None, "Línea no encontrada en Lista 1"
    abiertos = [i for i in items if i.raw_fields.get("eBajaRealizada") in (None, "")]
    if not abiertos and sobrescribir_observadas:
        # RPA la completó aunque se había observado: se reescribe encima.
        abiertos = [i for i in items if i.raw_fields.get("eBajaRealizada") == "Baja Observada"]
    if len(abiertos) > 1:
        # Varias gestiones abiertas (p. ej. una antigua): preferir la derivada a RPA.
        rpa = [i for i in abiertos if i.raw_fields.get("eRegularizadoCompleto") == "Se deriva para RPA"]
        if len(rpa) == 1:
            return rpa[0].id, ""
    if len(abiertos) == 1:
        return abiertos[0].id, ""
    if not abiertos:
        ya = ", ".join(f"{i.id}={i.estado_baja}" for i in items)
        return None, f"Sin gestión abierta (ya marcada: {ya})"
    return None, "Varias gestiones abiertas: " + ", ".join(i.id for i in abiertos)


def main(entrada: str, salida: str) -> None:
    list_id = os.getenv("SP_LIST_ID")
    if not list_id:
        sys.exit("Falta SP_LIST_ID en el entorno (.env).")

    df = pd.read_csv(entrada, dtype=str).fillna("")
    reader = GraphSharePointReader()
    carga, revisar = [], []

    for n, fila in enumerate(df.itertuples(index=False), start=1):
        linea = str(fila.Linea).strip()
        estado = estado_para(fila.Completado, fila.Observacion)
        otrs = getattr(fila, "OTRS", "")
        if not linea.isdigit():
            revisar.append({"Linea": linea, "OTRS": otrs, "Estado": estado, "Motivo": "Línea no numérica"})
            continue
        item_id, motivo = resolver_id(reader, list_id, linea, sobrescribir_observadas=(estado == "PROCESADO"))
        print(f"[{n}/{len(df)}] {linea} → {item_id or motivo}")
        if item_id:
            carga.append({"ID": item_id, "Linea": linea, "Estado": estado, "OTRS": otrs})
        else:
            revisar.append({"Linea": linea, "OTRS": otrs, "Estado": estado, "Motivo": motivo})

    with pd.ExcelWriter(salida) as xw:
        df_carga = pd.DataFrame(carga, columns=["ID", "Linea", "Estado", "OTRS"])
        df_carga.to_excel(xw, sheet_name="Carga", index=False)
        df_revisar = pd.DataFrame(revisar, columns=["Linea", "OTRS", "Estado", "Motivo"])
        df_revisar.to_excel(xw, sheet_name="Revisar", index=False)

    resumen = pd.Series([c["Estado"] for c in carga]).value_counts().to_dict() if carga else {}
    print(f"\n✅ Resueltas: {len(carga)} {resumen}  |  ⚠️ A revisar: {len(revisar)}")
    print(f"Archivo: {salida}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: python -m scripts.preparar_carga_por_linea entrada.csv salida.xlsx")
    main(sys.argv[1], sys.argv[2])
