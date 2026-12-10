"""Tests de la exportación de la tabla filtrada. Datos simulados."""
import pytest

from application.use_cases.exportar_gestiones import MAX_FILAS, construir_exportacion


def fila(id_, lista="Lista 1", baja="Baja Procesada", creado="2026-12-01T03:00:00Z"):
    return {"id": id_, "lista": lista, "linea": "70000000", "creado": creado, "estado": "Procesado",
            "baja_realizada": baja, "tipo_baja": "Baja Definitiva", "observaciones": None}


def test_hojas_columnas_y_fechas_en_hora_bolivia():
    hojas = construir_exportacion([fila("1"), fila("2", "Lista 2", "")], "Procesados · Lista 2")
    assert list(hojas) == ["Gestiones", "Resumen", "Filtros"]
    g = hojas["Gestiones"]
    assert list(g.columns)[:5] == ["ID", "Lista", "Línea", "Creado", "Estado"]
    assert (g.loc[0, "Creado"].day, g.loc[0, "Creado"].hour) == (30, 23)  # 03:00 UTC → 23:00 del día anterior
    assert g.loc[0, "Observaciones"] == ""  # None no sale como "None"
    res = hojas["Resumen"].set_index("Lista")
    assert res.loc["Total general", "Total"] == 2
    assert res.loc["Lista 2", "(sin estado)"] == 1
    assert hojas["Filtros"].loc[0, "Filtros aplicados"] == "Procesados · Lista 2"


def test_ignora_claves_desconocidas():
    hojas = construir_exportacion([{**fila("1"), "fields": {"x": 1}, "otra": "y"}])
    assert "otra" not in hojas["Gestiones"].columns


def test_sin_filas_no_falla():
    hojas = construir_exportacion([])
    assert len(hojas["Gestiones"]) == 0


def test_limite_de_filas():
    with pytest.raises(ValueError):
        construir_exportacion([fila(str(i)) for i in range(MAX_FILAS + 1)])
