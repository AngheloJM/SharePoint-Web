"""Convierte las hojas del reporte mensual en un .xlsx con formato legible."""
import io
from typing import Dict

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

AZUL = PatternFill("solid", fgColor="1F3864")
GRIS = PatternFill("solid", fgColor="D9E1F2")


def escribir_reporte_mensual(hojas: Dict[str, pd.DataFrame], titulo: str) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as xw:
        for nombre, df in hojas.items():
            df.to_excel(xw, sheet_name=nombre[:31], index=False, startrow=2)
            ws = xw.sheets[nombre[:31]]
            ws["A1"] = f"{titulo} — {nombre}"
            ws["A1"].font = Font(bold=True, size=13)

            for celda in ws[3]:
                celda.font = Font(bold=True, color="FFFFFF")
                celda.fill = AZUL
                celda.alignment = Alignment(wrap_text=True, vertical="center")
            ws.freeze_panes = "A4"
            if len(df) and ws.max_row > 3 and str(ws.cell(ws.max_row, 1).value) == "Total general":
                for celda in ws[ws.max_row]:
                    celda.font = Font(bold=True)
                    celda.fill = GRIS

            for i, col in enumerate(df.columns, start=1):
                letra = get_column_letter(i)
                largo = max([len(str(col))] + [len(str(v)) for v in df[col].head(500)])
                ws.column_dimensions[letra].width = min(max(10, largo + 2), 60)
                formato = None
                if col == "%":
                    formato = "0.0%"
                elif "(min)" in col or "(h)" in col or "Horas" in col:
                    formato = "0.00"
                elif pd.api.types.is_datetime64_any_dtype(df[col]) or col in (
                        "Creado", "Inicio Ejecución RPA", "Fin Ejecución RPA", "Fecha Gestión"):
                    formato = "dd/mm/yyyy hh:mm"
                if formato:
                    for fila in ws.iter_rows(min_row=4, min_col=i, max_col=i):
                        fila[0].number_format = formato
    return buffer.getvalue()
