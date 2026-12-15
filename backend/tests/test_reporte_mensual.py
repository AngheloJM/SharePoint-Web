"""Tests del reporte mensual: qué gestiones entran al mes y cómo se agregan.
Datos simulados (no son líneas reales)."""
from datetime import date

from application.use_cases.reporte_mensual import construir_reporte, normalizar, rango_de_mes
from domain.entities.sharepoint_item import SharePointItem


def l1(id_, **fields):
    base = {"eServicio": "Móvil", "eTipoGestion": "Se deriva para Baja", "nLineaCodigoHogar": "70000000"}
    return SharePointItem(id=str(id_), title="", raw_fields={**base, **fields}, source_list="gestion_baja")


def l2(id_, **fields):
    base = {"Title": "70000001", "eTipoNegocio": "B2C"}
    return SharePointItem(id=str(id_), title="", raw_fields={**base, **fields},
                          source_list="migracion_post_pre")


FIN_L1 = "Fecha_x0020_y_x0020_Hora_x0020_F"
FIN_L2 = "FechayHoraFinEjecuci_x00f3_nBaja"
INI = "FechayHoraEjecuci_x00f3_nBaja_RP"


def test_fecha_gestion_prioriza_fin_rpa_sobre_modified():
    r = normalizar(l1(1, eBajaRealizada="Baja Procesada", **{FIN_L1: "2026-11-30T12:00:00Z"},
                      Modified="2026-12-04T12:00:00Z"))
    assert r["Fecha Gestión"].month == 11
    assert r["Origen Fecha Gestión"] == "RPA (fin ejecución)"


def test_sin_fechas_rpa_usa_modified():
    r = normalizar(l1(1, eBajaRealizada="Baja Procesada", Modified="2026-11-10T12:00:00Z"))
    assert r["Origen Fecha Gestión"] == "Manual (última modificación)"


def test_corte_de_mes_en_hora_bolivia():
    # 01/12 02:00 UTC = 30/11 22:00 en Bolivia → cuenta en noviembre
    r = normalizar(l2(1, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-12-01T02:00:00Z"}))
    assert (r["Fecha Gestión"].month, r["Fecha Gestión"].day) == (11, 30)


def test_duracion_en_minutos():
    r = normalizar(l2(1, BajaRealizada="Baja Procesada", **{INI: "2026-11-05T10:00:00Z"},
                      **{FIN_L2: "2026-11-05T10:03:00Z"}))
    assert r["Duración RPA (min)"] == 3


def test_negocio_b2b_en_lista1_sale_de_eservicio():
    assert normalizar(l1(1, eServicio="Móvil B2B"))["Negocio"] == "B2B"


def test_resumen_cuenta_solo_gestiones_del_mes():
    items = [
        l1(1, eBajaRealizada="Baja Procesada", Modified="2026-11-03T15:00:00Z",
           Created="2026-11-01T15:00:00Z"),
        l1(2, eBajaRealizada="Baja Observada", Observaciones="Con deuda", Modified="2026-11-04T15:00:00Z"),
        l2(3, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-20T15:00:00Z"}),
        l2(4, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-10-31T15:00:00Z"}),  # octubre
        l1(5, Modified="2026-11-05T15:00:00Z", Created="2026-11-05T15:00:00Z"),  # pendiente: no es gestión
    ]
    hojas = construir_reporte([normalizar(i) for i in items], *rango_de_mes(2026, 11))
    res = hojas["Resumen"].set_index("Baja Realizada")
    assert res.loc["Baja Procesada", "Cantidad"] == 2
    assert res.loc["Baja Observada", "Cantidad"] == 1
    assert res.loc["Total general", "Cantidad"] == 3
    assert len(hojas["Detalle gestiones"]) == 3
    assert hojas["Observaciones"]["Observaciones"].iloc[0] == "Con deuda"
    # Ingresos de noviembre en Lista 1: items 1 y 5 (uno procesado, uno pendiente)
    ing = hojas["Ingresos"]
    assert ing.loc[ing["Día"] == "Total general", "Total ingresos"].iloc[0] == 2


def test_mes_sin_datos_no_falla():
    hojas = construir_reporte([], *rango_de_mes(2026, 11))
    assert list(hojas) == [
        "Resumen", "Por lista y tipo", "Por día", "Motivos", "Observaciones", "Ingresos", "Detalle gestiones",
    ]


def test_rango_de_mes_incluye_ultimo_dia():
    assert rango_de_mes(2026, 2) == (date(2026, 2, 1), date(2026, 2, 28))
    assert rango_de_mes(2024, 2)[1] == date(2024, 2, 29)


def test_rango_de_fechas_incluye_ambos_extremos():
    items = [
        l2(1, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-10T15:00:00Z"}),  # desde
        l2(2, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-12T23:00:00Z"}),  # hasta (19:00 BO)
        l2(3, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-13T03:00:00Z"}),  # 12/11 23:00 BO
        l2(4, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-13T05:00:00Z"}),  # 13/11 01:00 BO: fuera
        l2(5, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-11-09T15:00:00Z"}),  # antes: fuera
    ]
    hojas = construir_reporte([normalizar(i) for i in items], date(2026, 11, 10), date(2026, 11, 12))
    assert sorted(hojas["Detalle gestiones"]["ID"]) == ["1", "2", "3"]
