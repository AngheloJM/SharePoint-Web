"""Dashboard en tiempo real: actividad de hoy y pendientes de Lista 1 y Lista 2.

Dos ritmos, porque los costos en SharePoint son muy distintos (medido):
  - Actividad de hoy (filtro por Modified de hoy, ~2 s): se recalcula al pedirla si tiene > 60 s.
  - Pendientes (~1 min, sobre todo Lista 1): se recalculan en segundo plano cada 10 min y el
    endpoint devuelve siempre la última foto, sin hacer esperar a nadie.
Las pendientes (Lista 1 y Lista 2) se cuentan solo sobre gestiones creadas en el mes en curso
(desde el día 1 a las 00:00 hora Bolivia): las de meses anteriores que siguen sin estado se deben a
datos que los usuarios modificaron o eliminaron en SharePoint, no a trabajo pendiente del RPA.
"""
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from application.use_cases.motivos_observacion import resumir_motivos
from application.use_cases.reporte_mensual import (
    CAMPO_OBSERVACION_RPA,
    CAMPOS,
    ESTADOS,
    TZ_BOLIVIA,
    normalizar,
)
from domain.entities.sharepoint_item import SharePointItem
from domain.ports.sharepoint_reader import SharePointReader

logger = logging.getLogger(__name__)

TTL_HOY = 60
TTL_PENDIENTES = 600
VENTANA_MOTIVOS_DIAS = 30
FUENTES = (("SP_LIST_ID", "gestion_baja", "l1"), ("SP_LIST_ID_2", "migracion_post_pre", "l2"))

SELECT_PENDIENTES_L1 = (
    "eServicio,eRetencionEfectiva,eTipoGestion,eFormularioPendiente,eDeudaPendiente,"
    "eRegularizadoCompleto,eBajaRealizada,nLineaCodigoHogar,Created"
)


def select_reporte(fuente: str) -> str:
    c = CAMPOS[fuente]
    return ",".join([c["linea"], c["estado"], c["tipo"], c["deuda"], c["inicio"], c["fin"],
                     CAMPO_OBSERVACION_RPA, "Observaciones", "Created", "Modified", c["select_extra"]])


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") if dt else None


def resumir_hoy(items: List[SharePointItem], hoy: datetime) -> Dict[str, Any]:
    """Gestiones cuya fecha de gestión (hora Bolivia) es `hoy`, por estado, lista y hora. Pura."""
    dia = hoy.date()
    por_estado: Dict[str, Dict[str, int]] = {}
    por_hora = [{"hora": h, "l1": 0, "l2": 0} for h in range(24)]
    ingresos = {"l1": 0, "l2": 0}
    ultima_rpa: Optional[datetime] = None
    duraciones: List[float] = []
    gestionadas_hoy: List[Dict[str, Any]] = []

    for it in items:
        lista = "l1" if it.source_list == "gestion_baja" else "l2"
        r = normalizar(it)
        if r["_ingreso"] and r["Creado"] and r["Creado"].date() == dia:
            ingresos[lista] += 1
        fecha = r["Fecha Gestión"]
        if not r["Baja Realizada"] or not fecha or fecha.date() != dia:
            continue
        gestionadas_hoy.append(r)
        fila = por_estado.setdefault(r["Baja Realizada"], {"l1": 0, "l2": 0})
        fila[lista] += 1
        por_hora[fecha.hour][lista] += 1
        if r["Fin Ejecución RPA"]:
            ultima_rpa = max(ultima_rpa or r["Fin Ejecución RPA"], r["Fin Ejecución RPA"])
        if r["Duración RPA (min)"] is not None:
            duraciones.append(r["Duración RPA (min)"])

    orden = [e for e in ESTADOS if e in por_estado] + sorted(set(por_estado) - set(ESTADOS))
    estados = [{"estado": e, **por_estado[e], "total": por_estado[e]["l1"] + por_estado[e]["l2"]}
               for e in orden]
    return {
        "fecha": dia.isoformat(),
        "total": sum(e["total"] for e in estados),
        "por_estado": estados,
        "por_hora": por_hora,
        "ingresos": ingresos,
        "ultima_ejecucion_rpa": _iso(ultima_rpa),
        "duracion_promedio_min": round(sum(duraciones) / len(duraciones), 2) if duraciones else None,
        "motivos": resumir_motivos(gestionadas_hoy),
    }


def resumir_motivos_ventana(items: List[SharePointItem], desde: datetime, hasta: datetime) -> Dict[str, Any]:
    """Motivos de observación de las gestiones con fecha de gestión en [desde, hasta] (Bolivia). Pura."""
    gest = []
    for it in items:
        r = normalizar(it)
        if r["Baja Realizada"] and r["Fecha Gestión"] and desde <= r["Fecha Gestión"] <= hasta:
            gest.append(r)
    return {
        "desde": desde.date().isoformat(),
        "hasta": hasta.date().isoformat(),
        "dias": VENTANA_MOTIVOS_DIAS,
        "gestionadas": len(gest),
        "por_estado": resumir_motivos(gest),
    }


def inicio_mes_bolivia(ahora: Optional[datetime] = None) -> datetime:
    """Día 1 del mes en curso a las 00:00 hora Bolivia, expresado en UTC."""
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(TZ_BOLIVIA)
    return ahora.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def _del_mes(item: SharePointItem, desde: Optional[datetime]) -> bool:
    if desde is None:
        return True
    creado = item.fecha_creacion
    return creado is None or creado >= desde


def contar_pendientes(items_l1: List[SharePointItem], items_l2: List[SharePointItem],
                      desde: Optional[datetime] = None) -> Dict[str, int]:
    """Cuenta pendientes; con `desde` (UTC) solo las creadas a partir de esa fecha."""
    l1 = [i for i in items_l1 if _del_mes(i, desde)]
    l2 = [i for i in items_l2 if _del_mes(i, desde)]
    return {
        "l1": sum(i.es_pendiente() for i in l1),
        "l2": sum(i.es_pendiente() for i in l2),
        "mal_cargadas_l1": sum(i.es_mal_cargada() for i in l1),
    }


class DashboardService:
    """Guarda en memoria la última foto del dashboard (una por proceso del backend)."""

    def __init__(self, reader_factory: Callable[[], SharePointReader]):
        self.reader_factory = reader_factory
        self._lock = threading.Lock()
        self._hoy: Optional[Dict[str, Any]] = None
        self._hoy_ts = 0.0
        self._pend: Optional[Dict[str, Any]] = None
        self._pend_ts = 0.0
        self._calculando = False
        self._error_pend: Optional[str] = None
        self._motivos: Optional[Dict[str, Any]] = None
        self._error_motivos: Optional[str] = None
        # Una muestra por cálculo de pendientes (cada 10 min): ~2 días. Se pierde si el servidor se reinicia.
        self._historial: deque = deque(maxlen=288)

    # --- actividad de hoy ---
    def _calcular_hoy(self) -> Dict[str, Any]:
        reader = self.reader_factory()
        ahora = datetime.now(TZ_BOLIVIA)
        inicio_utc = ahora.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        filtro = f"fields/Modified ge '{inicio_utc:%Y-%m-%dT%H:%M:%SZ}'"
        items: List[SharePointItem] = []
        for env, fuente, _ in FUENTES:
            list_id = os.getenv(env)
            if list_id:
                items += reader.get_items(list_id, fuente, filter_query=filtro,
                                          select_query=select_reporte(fuente), max_items=50_000)
        resumen = resumir_hoy(items, ahora.replace(tzinfo=None))
        resumen["actualizado"] = _iso(ahora.replace(tzinfo=None))
        return resumen

    # --- pendientes (pesado, en segundo plano) ---
    def _calcular_pendientes(self) -> None:
        try:
            reader = self.reader_factory()
            desde = inicio_mes_bolivia()
            l1: List[SharePointItem] = []
            l2: List[SharePointItem] = []
            if os.getenv("SP_LIST_ID"):
                l1 = reader.get_items(os.getenv("SP_LIST_ID"), "gestion_baja",
                                      filter_query=f"fields/Created ge '{desde:%Y-%m-%dT%H:%M:%SZ}'",
                                      select_query=SELECT_PENDIENTES_L1, max_items=500_000)
            if os.getenv("SP_LIST_ID_2"):
                l2 = reader.get_items(os.getenv("SP_LIST_ID_2"), "migracion_post_pre",
                                      filter_query="fields/BajaRealizada eq null",
                                      select_query="Title,BajaRealizada,Created", max_items=500_000)
            conteo = contar_pendientes(l1, l2, desde)
            ahora = datetime.now(TZ_BOLIVIA).replace(tzinfo=None)
            with self._lock:
                desde_bo = desde.astimezone(TZ_BOLIVIA).replace(tzinfo=None)
                self._pend = {**conteo, "desde": _iso(desde_bo), "actualizado": _iso(ahora)}
                self._pend_ts = time.time()
                self._error_pend = None
                self._historial.append({"t": _iso(ahora), "l1": conteo["l1"], "l2": conteo["l2"]})
        except Exception as e:  # el dashboard sigue mostrando la última foto buena
            logger.exception("Error al calcular pendientes del dashboard")
            with self._lock:
                self._error_pend = str(e)[:200]
                self._pend_ts = time.time() - TTL_PENDIENTES + 60  # reintenta en ~1 min
        self._calcular_motivos()
        with self._lock:
            self._calculando = False

    # --- motivos de observación de los últimos 30 días (mismo hilo, después de pendientes) ---
    def _calcular_motivos(self) -> None:
        try:
            reader = self.reader_factory()
            hasta = datetime.now(TZ_BOLIVIA)
            desde = (hasta - timedelta(days=VENTANA_MOTIVOS_DIAS - 1)).replace(hour=0, minute=0, second=0,
                                                                               microsecond=0)
            # Todo lo gestionado desde `desde` tiene Modified >= desde (un día de margen por la zona horaria).
            margen = (desde - timedelta(days=1)).astimezone(timezone.utc)
            filtro = f"fields/Modified ge '{margen:%Y-%m-%dT%H:%M:%SZ}'"
            items: List[SharePointItem] = []
            for env, fuente, _ in FUENTES:
                list_id = os.getenv(env)
                if list_id:
                    items += reader.get_items(list_id, fuente, filter_query=filtro,
                                              select_query=select_reporte(fuente), max_items=500_000)
            res = resumir_motivos_ventana(items, desde.replace(tzinfo=None), hasta.replace(tzinfo=None))
            res["actualizado"] = _iso(hasta.replace(tzinfo=None))
            with self._lock:
                self._motivos, self._error_motivos = res, None
        except Exception as e:  # se mantiene la última foto buena
            logger.exception("Error al calcular motivos de observación del dashboard")
            with self._lock:
                self._error_motivos = str(e)[:200]

    def _lanzar_pendientes_si_toca(self) -> None:
        with self._lock:
            if self._calculando or time.time() - self._pend_ts < TTL_PENDIENTES:
                return
            self._calculando = True
        threading.Thread(target=self._calcular_pendientes, daemon=True, name="dashboard-pendientes").start()

    def resumen(self) -> Dict[str, Any]:
        self._lanzar_pendientes_si_toca()
        if self._hoy is None or time.time() - self._hoy_ts > TTL_HOY:
            hoy = self._calcular_hoy()
            with self._lock:
                self._hoy, self._hoy_ts = hoy, time.time()
        with self._lock:
            return {
                "generado": _iso(datetime.now(TZ_BOLIVIA).replace(tzinfo=None)),
                "hoy": self._hoy,
                "pendientes": self._pend,
                "pendientes_calculando": self._calculando,
                "pendientes_error": self._error_pend,
                "motivos_ventana": self._motivos,
                "motivos_ventana_error": self._error_motivos,
                "historial": list(self._historial),
                "intervalo_hoy_s": TTL_HOY,
                "intervalo_pendientes_s": TTL_PENDIENTES,
            }
