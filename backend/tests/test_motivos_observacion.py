"""Tests de la clasificación de motivos de observación. Textos con el formato que escribe el RPA;
números, planes y líneas son simulados."""
from datetime import date, datetime

from application.use_cases.dashboard import resumir_hoy, resumir_motivos_ventana
from application.use_cases.motivos_observacion import clasificar, detalle, resumir_motivos
from application.use_cases.reporte_mensual import construir_reporte, normalizar
from domain.entities.sharepoint_item import SharePointItem

FIN_L2 = "FechayHoraFinEjecuci_x00f3_nBaja"


def l2(i, estado, obs, fin="2026-12-10T14:00:00Z"):
    return SharePointItem(str(i), "", {"Title": "70000001", "BajaRealizada": estado, "Observaciones": obs,
                                       FIN_L2: fin}, "migracion_post_pre")


def test_clasificar_mensajes_del_rpa():
    casos = {
        "Línea presenta 3 factura(s) pendientes de pago": "deuda",
        "[PasoPostAPreAction] La baja no se realizó — IDCTL está en COR": "idctl_cor",
        "[ValidationPlanAction] Plan fuera de catálogo: Plan comercial /Plan X": "plan_fuera_catalogo",
        "[ValidationPlanAction] Plan no habilitado para la lista: Plan Y": "plan_no_habilitado",
        "[ValidationEstadoCuentaAction] Línea realizó Port Out": "portabilidad",
        "[ValidationEstadoCuentaAction] Línea se encuentra en proceso de portación": "portabilidad",
        "Linea PORTADA": "portabilidad",
        "[PasoPostAPreAction] error: EL ESTADO DE LA CUENTA ES INVALIDO": "estado_cuenta",
        "[ValidationEstadoCuentaAction] Línea se encuentra en estado eliminado.": "estado_cuenta",
        "RECURSOS PROPIOS ACTIVOS": "recursos_propios",
        "Linea se encuentra bloqueada por otra aplicacion": "bloqueada",
        "[EliminacionServiciosAction] No se pudo acceder a la pantalla": "error_rpa",
        "[CapturaDatosAction] Fecha inválida detectada: '1/2/3'": "error_rpa",
        "": "sin_observacion",
        None: "sin_observacion",
        "Cliente llamó para consultar": "otros",
    }
    for texto, esperado in casos.items():
        assert clasificar(texto) == esperado, texto


def test_detalle_muestra_el_plan_y_oculta_numeros_en_otros():
    assert detalle("[ValidationPlanAction] Plan fuera de catálogo: Plan X /Inicial A",
                   "plan_fuera_catalogo") == "Plan X /Inicial A"
    assert detalle("Caso 12345 sin regla", "otros") == "Caso # sin regla"
    assert detalle("Línea presenta 2 factura(s) pendientes de pago", "deuda") is None


def test_resumir_motivos_por_estado_lista_y_porcentaje():
    def reg(estado, lista, obs):
        return {"Baja Realizada": estado, "Lista": lista, "Observaciones": obs}

    regs = [
        reg("Baja Observada", "Lista 2 - X", "Línea presenta 1 factura(s) pendientes de pago"),
        reg("Baja Observada", "Lista 2 - X", "Línea presenta 2 factura(s) pendientes de pago"),
        reg("Baja Observada", "Lista 1 - Y", "Plan fuera de catálogo: Plan Z"),
        reg("Baja Desestimada", "Lista 2 - X", "Línea realizó Port Out"),
        reg("Baja Procesada", "Lista 2 - X", ""),
    ]
    r = resumir_motivos(regs)
    obs = r["Baja Observada"]
    assert obs["total"] == 3
    assert obs["motivos"][0] == {"clave": "deuda", "motivo": "Deuda: facturas pendientes de pago",
                                 "l1": 0, "l2": 2, "total": 2, "pct": 66.7, "detalle": []}
    assert obs["motivos"][1]["detalle"] == [{"texto": "Plan Z", "total": 1}]
    assert r["Baja Desestimada"]["motivos"][0]["clave"] == "portabilidad"


def test_dashboard_incluye_motivos_de_hoy_y_de_la_ventana():
    items = [
        l2(1, "Baja Observada", "Línea presenta 1 factura(s) pendientes de pago"),
        l2(2, "Baja Observada", "IDCTL está en COR"),
        l2(3, "Baja Procesada", ""),
        l2(4, "Baja Observada", "IDCTL está en COR", fin="2026-11-01T14:00:00Z"),  # fuera de hoy
    ]
    hoy = resumir_hoy(items, datetime(2026, 12, 10, 15, 0))
    assert hoy["motivos"]["Baja Observada"]["total"] == 2
    v = resumir_motivos_ventana(items, datetime(2026, 11, 11), datetime(2026, 12, 10, 23, 59))
    assert v["gestionadas"] == 3
    assert v["por_estado"]["Baja Observada"]["total"] == 2


def test_reporte_tiene_hoja_motivos_y_columna_motivo():
    items = [l2(1, "Baja Observada", "Línea presenta 1 factura(s) pendientes de pago"),
             l2(2, "Baja Observada", "Línea presenta 4 factura(s) pendientes de pago"),
             l2(3, "Baja Desestimada", "Línea realizó Port Out"),
             l2(4, "Baja Procesada", "")]
    hojas = construir_reporte([normalizar(i) for i in items], date(2026, 12, 1), date(2026, 12, 31))
    mot = hojas["Motivos"]
    fila = mot[mot["Motivo"] == "Deuda: facturas pendientes de pago"].iloc[0]
    assert fila["Total"] == 2 and fila["% del estado"] == 100.0
    assert mot.iloc[-1]["Baja Realizada"] == "Total general" and mot.iloc[-1]["Total"] == 3
    det = hojas["Detalle gestiones"].set_index("ID")
    assert det.loc["3", "Motivo"] == "Portabilidad (port out / en portación)"
    assert det.loc["4", "Motivo"] == ""
