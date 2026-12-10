"""Diagnóstico de una línea: busca sus gestiones en Lista 1 y Lista 2 y devuelve
el estado, la observación, las fechas del RPA y todos sus campos.

Modos de búsqueda:
  - "linea": por número de línea (Lista 1: nLineaCodigoHogar, Lista 2: Title).
  - "id":    por ID de SharePoint (se consulta en ambas listas; cada resultado indica su lista).
  - "auto":  ambos (compatibilidad con el comportamiento anterior).
"""
import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from application.use_cases.reporte_mensual import CAMPO_OBSERVACION_RPA, normalizar
from application.use_cases.reporte_mensual import _fecha as fecha_bolivia
from domain.entities.sharepoint_item import SharePointItem
from domain.ports.sharepoint_reader import SharePointReader

logger = logging.getLogger(__name__)

MODOS = ("auto", "linea", "id")

FUENTES = (("SP_LIST_ID", "gestion_baja"), ("SP_LIST_ID_2", "migracion_post_pre"))

# Número y nombre real de cada lista en SharePoint, para mostrarlos en el resultado.
LISTAS = {
    "gestion_baja": ("Lista 1", "Gestión Baja de Servicio Móvil u Hogar"),
    "migracion_post_pre": ("Lista 2", "Ejecución Migración PostPago a PrePago"),
}

# Campo con el número de línea en cada lista.
CAMPO_LINEA = {"gestion_baja": "nLineaCodigoHogar", "migracion_post_pre": "Title"}

# Campos técnicos de SharePoint que no aportan al usuario en "todos los campos".
_CAMPOS_SISTEMA = {
    "ContentType", "Attachments", "Edit", "LinkTitle", "LinkTitleNoMenu", "ItemChildCount",
    "FolderChildCount", "DocIcon", "id", "ComplianceAssetId", "AppAuthor", "AppEditor",
}

# Nombres visibles de las columnas (leídos de Graph /columns; comunes a ambas listas).
ETIQUETAS = {
    "nLineaContacto": "Línea Contacto",
    "nLineaCodigoHogar": "Línea Móvil / Código Hogar",
    "uAsesor": "Asesor",
    "sFechaHora": "Fecha y Hora",
    "eTipoLlamada": "Tipo de Llamada",
    "eServicio": "Servicio",
    "eTipoPlan": "Tipo de Plan",
    "nTbm": "TBM",
    "eIntentoUno": "Intento 1 (24 Hrs)",
    "eIntentoDos": "Intento 2 (48 Hrs)",
    "uAsesor2doContacto": "Asesor de 2 Contacto",
    "dFechaHora2doContacto": "Fecha y Hora de 2 Contacto",
    "eIntentoTres": "Intento 3 (72 Hrs)",
    "uAsesor3roContacto": "Asesor de 3 Contacto",
    "dFechaHora3roContacto": "Fecha y Hora de 3 Contacto",
    "eLlamadaBaja": "Llamada de Baja",
    "eMotivoBaja": "Descripción del Motivo de Baja/Detalle de Gestión Realizada",
    "sDescripcionMotivoBaja": "Descripción del Motivo de Baja",
    "eRetencionUtilizada": "Retención Utilizada",
    "eRetencionEfectiva": "¿Retención Efectiva?",
    "eTipoBaja": "Tipo de Baja",
    "TipodeBaja": "Tipo de Baja",
    "eBajaUnoCinco": "Baja del 1 a 5",
    "eValorResidualComodato": "Valor Residual Comodato",
    "nMontoValorResidualComodato": "Monto Valor Residual Comodato",
    "MontoValorResidualComodato": "Monto Valor Residual Comodato",
    "sLinkViaFirma": "Link Vía Firma",
    "sCodigoViaFirma": "Código ID Vía Firma",
    "sOTRS": "OTRS",
    "eFormularioPendiente": "Formulario Pendiente",
    "eDeudaPendiente": "Deuda Pendiente",
    "DeudaPendiente": "Deuda Pendiente",
    "eContactado": "Contactado",
    "eRegularizadoCompleto": "Regularizado Completo",
    "eClienteContactadoObservacion": "Cliente Contactado con Observación",
    "eBajaRealizada": "Baja Realizada",
    "BajaRealizada": "Baja Realizada",
    "sFeedbackAsesor": "Feedback a Asesor",
    "sComentario": "Comentario",
    "eMotivoIntencionBaja": "Motivo Intención de Baja",
    "eTipoGestion": "Tipo de Gestión",
    "sCorreoElectronicoTitular": "Correo Electrónico del Titular",
    "eEstado": "Estado",
    "eTipoNegocio": "Tipo de Negocio",
    "fkPreferenciaLlamada": "Preferencia de Llamada",
    "RecursosPrePagos": "Recursos PrePagos",
    "VigenciaRecursosPrePagos": "Vigencia Recursos PrePagos",
    "RecursosPrePagosDobleCarga": "Recursos PrePagos DobleCarga",
    "VigenciaRecursosPrePagosDobleCar": "Vigencia Recursos PrePagos DobleCarga",
    "BilleterasPrePago": "Billeteras PrePago",
    "EscaladoaBilling": "Escalado a Billing",
    "NoContrato": "No Contrato",
    "TipoPlan": "Tipo Plan",
    "FechayHoraEjecuci_x00f3_nBaja_RP": "Fecha y Hora Inicio Ejecución Baja_RPA",
    "Fecha_x0020_y_x0020_Hora_x0020_F": "Fecha y Hora Fin Ejecución Baja_RPA",
    "FechayHoraFinEjecuci_x00f3_nBaja": "Fecha y Hora Fin Ejecución Baja_RPA",
    "Fecha_x0020_y_x0020_Hora_x0020_O": "Fecha y Hora Observación Baja_RPA",
    "PlanConsumoyComercialAsignado_RP": "Plan Consumo y Comercial Asignado_RPA",
    "Antiguedadcuentaactiva_RPA": "Antigüedad cuenta activa_RPA",
    "dFechaDerivacionRPA": "Fecha Derivación a RPA",
    "dFechaFormPendiente": "Fecha Formulario Pendiente",
    "dFechaFormCompletado": "Fecha Formulario Completado",
    "dFechaFormRegularizado": "Fecha Formulario Regularizado",
    "dFechaConDeudaPendiente": "Fecha Con Deuda Pendiente",
    "dFechaSinDeudaPendiente": "Fecha Sin Deuda Pendiente",
    "dFechaSeDerivaBaja": "Fecha se deriva para Baja",
    "dFechaDerivacion2RPA": "Fecha Derivación 2 RPA",
    "Created": "Creado",
    "Modified": "Modificado",
    "Author": "Creado por",
    "Editor": "Modificado por",
    "_UIVersionString": "Versión",
}
# Title significa cosas distintas en cada lista.
ETIQUETA_TITLE = {"gestion_baja": "EH", "migracion_post_pre": "Línea Móvil / Código Hogar"}

_HEX = re.compile(r"_x([0-9a-fA-F]{4})_")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def etiqueta(campo: str, fuente: str = "gestion_baja") -> str:
    """Nombre visible de la columna; si no se conoce, decodifica el nombre interno
    ('Fecha_x0020_y' → 'Fecha y')."""
    if campo == "Title":
        return ETIQUETA_TITLE.get(fuente, "Título")
    return ETIQUETAS.get(campo) or _HEX.sub(lambda m: chr(int(m.group(1), 16)), campo)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _valor(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(_valor(x) for x in v)
    if isinstance(v, dict):
        return str(v.get("LookupValue") or v.get("Email") or v)
    if isinstance(v, bool):
        return "Sí" if v else "No"
    s = str(v).strip()
    if _ISO.match(s):  # fechas de Graph (UTC) → hora de Bolivia
        return fecha_bolivia(s).strftime("%d/%m/%Y %H:%M")
    return s[:-2] if s.endswith(".0") and s[:-2].isdigit() else s


def todos_los_campos(item: SharePointItem) -> List[Dict[str, str]]:
    """Campos con valor, sin los técnicos de SharePoint, ordenados por nombre legible."""
    out = []
    for campo, v in item.raw_fields.items():
        if (campo.startswith(("@", "OData")) or (campo.startswith("_") and campo != "_UIVersionString")
                or campo in _CAMPOS_SISTEMA
                or campo.endswith("LookupId") or v in (None, "", [])):
            continue
        out.append({"campo": campo, "etiqueta": etiqueta(campo, item.source_list), "valor": _valor(v)})
    return sorted(out, key=lambda c: c["etiqueta"].lower())


def detalle(item: SharePointItem) -> Dict[str, Any]:
    """Respuesta del diagnóstico para una gestión (cualquiera de las dos listas)."""
    n = normalizar(item)
    f = item.raw_fields
    diag = item.diagnostico() if item.source_list == "gestion_baja" else {"estado": None, "faltantes": []}
    numero, nombre = LISTAS[item.source_list]
    return {
        "id": item.id,
        "lista": item.source_list,
        "lista_numero": numero,
        "lista_nombre": nombre,
        "title": item.title,
        "phone_number": item.phone_number,
        "tipo_baja": item.tipo_baja_display,
        "baja_realizada": n["Baja Realizada"] or None,
        "observaciones": n["Observaciones"] or None,
        "deuda_pendiente": n["Deuda Pendiente"] or None,
        "negocio": n["Negocio"],
        "otrs": _valor(f.get("sOTRS")) or None,
        "servicio": _valor(f.get("eServicio")) or None,
        "tipo_gestion": _valor(f.get("eTipoGestion")) or None,
        "created": _iso(n["Creado"]),
        "modified": _iso(fecha_bolivia(f.get("Modified"))),
        "inicio_rpa": _iso(n["Inicio Ejecución RPA"]),
        "fin_rpa": _iso(n["Fin Ejecución RPA"]),
        "observacion_rpa": _iso(fecha_bolivia(f.get(CAMPO_OBSERVACION_RPA))),
        "duracion_rpa_min": n["Duración RPA (min)"],
        # Diagnóstico del flujo (solo Lista 1): Pendiente / Procesado / Mal cargada / Otro
        "estado": diag["estado"],
        "faltantes": diag["faltantes"],
        "campos": todos_los_campos(item),
    }


class DiagnosticarUseCase:
    def __init__(self, reader: SharePointReader):
        self.reader = reader

    def _releer(self, list_id: str, fuente: str, item: SharePointItem) -> SharePointItem:
        """La consulta filtrada (por línea) puede devolver una copia atrasada justo después de
        editar en SharePoint; la lectura directa por ID trae siempre el último valor."""
        try:
            return self.reader.get_item_by_id(list_id, fuente, item.id) or item
        except Exception as e:
            logger.info("No se pudo releer %s/%s, se usa el de la búsqueda: %s", fuente, item.id, e)
            return item

    def execute(self, q: str, modo: str = "auto") -> List[SharePointItem]:
        q = (q or "").strip()
        # ID y línea son numéricos; evita inyección OData y búsquedas inválidas.
        if not q.isdigit() or modo not in MODOS:
            return []

        encontrados: Dict[tuple, SharePointItem] = {}
        for env, fuente in FUENTES:
            list_id = os.getenv(env)
            if not list_id:
                continue

            if modo in ("auto", "id"):
                try:
                    it = self.reader.get_item_by_id(list_id, fuente, q)
                    if it:
                        encontrados[(fuente, it.id)] = it
                except Exception as e:
                    logger.info("Diagnóstico por ID %s en %s: %s", q, fuente, e)

            if modo in ("auto", "linea"):
                campo = CAMPO_LINEA[fuente]
                try:
                    items = self.reader.get_items(list_id, fuente,
                                                  filter_query=f"fields/{campo} eq '{q}'", max_items=50)
                    for it in items:
                        if (fuente, it.id) not in encontrados:
                            encontrados[(fuente, it.id)] = self._releer(list_id, fuente, it)
                except Exception as e:
                    logger.warning("Diagnóstico por línea %s en %s falló: %s", q, fuente, e)

        # Lo más reciente primero.
        return sorted(encontrados.values(), key=lambda i: str(i.raw_fields.get("Created") or ""),
                      reverse=True)
