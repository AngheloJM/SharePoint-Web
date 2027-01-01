"""Tests del dashboard (funciones puras + servicio con lector simulado). Datos simulados."""
import time
from datetime import datetime, timezone

from application.use_cases.dashboard import (
    DashboardService,
    contar_pendientes,
    inicio_mes_bolivia,
    resumir_hoy,
)
from domain.entities.sharepoint_item import SharePointItem

FIN_L1 = "Fecha_x0020_y_x0020_Hora_x0020_F"
FIN_L2 = "FechayHoraFinEjecuci_x00f3_nBaja"
HOY = datetime(2026, 12, 10, 15, 0)


def l1(i, **f):
    base = {"eServicio": "Móvil", "eTipoGestion": "Se deriva para Baja", "nLineaCodigoHogar": "70000000",
            "eRetencionEfectiva": "NO", "eFormularioPendiente": "Formulario Regularizado",
            "eDeudaPendiente": "Sin Deuda", "eRegularizadoCompleto": "Se deriva para RPA"}
    return SharePointItem(str(i), "", {**base, **f}, "gestion_baja")


def l2(i, **f):
    return SharePointItem(str(i), "", {"Title": "70000001", **f}, "migracion_post_pre")


def test_resumir_hoy_cuenta_por_estado_lista_y_hora_bolivia():
    items = [
        l1(1, eBajaRealizada="Baja Procesada", **{FIN_L1: "2026-12-10T14:10:00Z"}),   # 10:10 BO
        l1(2, eBajaRealizada="Baja Observada", Modified="2026-12-10T19:00:00Z"),      # 15:00 BO, manual
        l2(3, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-12-10T14:30:00Z"}),    # 10:30 BO
        l2(4, BajaRealizada="Baja Procesada", **{FIN_L2: "2026-12-10T03:00:00Z"}),    # 09/12 23:00 BO: ayer
        l1(5, eBajaRealizada="", Modified="2026-12-10T15:00:00Z", Created="2026-12-10T15:00:00Z"),
    ]
    r = resumir_hoy(items, HOY)
    assert r["total"] == 3
    estados = {e["estado"]: e for e in r["por_estado"]}
    assert estados["Baja Procesada"] == {"estado": "Baja Procesada", "l1": 1, "l2": 1, "total": 2}
    assert estados["Baja Observada"]["l1"] == 1
    assert r["por_hora"][10] == {"hora": 10, "l1": 1, "l2": 1}
    assert r["por_hora"][15]["l1"] == 1
    assert r["ingresos"] == {"l1": 1, "l2": 0}
    assert r["ultima_ejecucion_rpa"] == "2026-12-10T10:30:00"
    assert [e["estado"] for e in r["por_estado"]][0] == "Baja Procesada"  # orden fijo de ESTADOS


def test_contar_pendientes():
    c = contar_pendientes([l1(1, eBajaRealizada=""), l1(2, eBajaRealizada="", eDeudaPendiente="Con Deuda"),
                           l1(3, eBajaRealizada="Baja Procesada")],
                          [l2(4), l2(5, BajaRealizada="Baja Procesada")])
    assert c == {"l1": 1, "l2": 1, "mal_cargadas_l1": 1}


def test_inicio_mes_bolivia_en_utc():
    # 01/01 02:00 UTC todavía es 31/12 22:00 en Bolivia: el mes en curso es diciembre
    assert inicio_mes_bolivia(datetime(2027, 1, 1, 2, 0, tzinfo=timezone.utc)) == \
        datetime(2026, 12, 1, 4, 0, tzinfo=timezone.utc)
    assert inicio_mes_bolivia(datetime(2027, 1, 1, 5, 0, tzinfo=timezone.utc)) == \
        datetime(2027, 1, 1, 4, 0, tzinfo=timezone.utc)


def test_contar_pendientes_solo_del_mes_en_curso():
    desde = datetime(2026, 12, 1, 4, 0, tzinfo=timezone.utc)
    c = contar_pendientes([l1(1, eBajaRealizada="", Created="2026-12-01T04:00:00Z"),
                           l1(2, eBajaRealizada="", Created="2026-12-01T03:59:59Z"),   # 30/11 en Bolivia
                           l1(3, eBajaRealizada="", eDeudaPendiente="Con Deuda",
                              Created="2026-11-20T10:00:00Z")],
                          [l2(4, Created="2026-12-15T10:00:00Z"), l2(5, Created="2026-10-02T10:00:00Z")],
                          desde)
    assert c == {"l1": 1, "l2": 1, "mal_cargadas_l1": 0}


class FakeReader:
    def __init__(self):
        self.llamadas = []

    def get_items(self, list_id, source, filter_query="", **kw):
        self.llamadas.append((source, filter_query))
        return [l2(9)] if source == "migracion_post_pre" and "BajaRealizada eq null" in filter_query else []


def test_servicio_calcula_pendientes_en_segundo_plano_y_guarda_historial(monkeypatch):
    monkeypatch.setenv("SP_LIST_ID", "a")
    monkeypatch.setenv("SP_LIST_ID_2", "b")
    reader = FakeReader()
    svc = DashboardService(lambda: reader)
    primero = svc.resumen()
    assert primero["hoy"]["total"] == 0
    for _ in range(50):  # espera al hilo de pendientes
        if not svc.resumen()["pendientes_calculando"]:
            break
        time.sleep(0.02)
    datos = svc.resumen()
    assert datos["pendientes"]["l2"] == 1
    assert len(datos["historial"]) == 1
    # Dentro del TTL no vuelve a consultar SharePoint
    n = len(reader.llamadas)
    svc.resumen()
    assert len(reader.llamadas) == n
