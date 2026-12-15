"""Clasifica el texto de «Observaciones» de una baja en un motivo y resume los motivos.

El RPA escribe mensajes con formato estable («[ValidationPlanAction] Plan fuera de catálogo: …»,
«Línea presenta 2 factura(s) pendientes de pago»), así que basta con reglas por palabras clave:
no hace falta IA ni enviar datos fuera. Las reglas salen de los textos reales de oct–dic 2026;
lo que no encaje cae en «Otros» y se ve en el detalle para agregar una regla nueva.
"""
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Tuple

ESTADOS_CON_MOTIVO = ("Baja Observada", "Baja Desestimada")

# (clave, etiqueta, patrón sobre el texto normalizado). El orden importa: gana la primera.
REGLAS: Tuple[Tuple[str, str, str], ...] = (
    ("deuda", "Deuda: facturas pendientes de pago", r"factura.*pendiente|pendientes? de pago"),
    ("idctl_cor", "IDCTL en COR", r"idctl esta en cor"),
    ("plan_fuera_catalogo", "Plan fuera de catálogo", r"fuera de catalogo"),
    ("plan_no_habilitado", "Plan no habilitado para la lista", r"no habilitado para la lista"),
    ("portabilidad", "Portabilidad (port out / en portación)", r"port out|portacion|portada|portabilidad"),
    ("estado_cuenta", "Estado de cuenta inválido o eliminado",
     r"estado de (la )?cuenta|estado eliminado|no se encontro cns"),
    ("recursos_propios", "Recursos propios activos", r"recursos propios"),
    ("bloqueada", "Línea bloqueada por otra aplicación", r"bloquead"),
    ("error_rpa", "Error técnico del RPA",
     r"no se pudo|fecha invalida|ocr|ilegible|elemento requerido|error"),
)
SIN_OBSERVACION = ("sin_observacion", "Sin observación")
OTROS = ("otros", "Otros")
ETIQUETAS = {c: e for c, e, _ in REGLAS} | {SIN_OBSERVACION[0]: SIN_OBSERVACION[1], OTROS[0]: OTROS[1]}

_COMPILADAS = tuple((c, re.compile(p)) for c, _, p in REGLAS)
_CON_DETALLE = {"plan_fuera_catalogo", "plan_no_habilitado"}  # el detalle útil es el plan


def _normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t).strip()


def clasificar(texto: Optional[str]) -> str:
    """Clave del motivo de una observación."""
    t = _normalizar(str(texto or ""))
    if not t:
        return SIN_OBSERVACION[0]
    for clave, patron in _COMPILADAS:
        if patron.search(t):
            return clave
    return OTROS[0]


def detalle(texto: Optional[str], clave: str) -> Optional[str]:
    """Sub-motivo legible: el plan para los motivos de plan; el texto (sin números) para «Otros»."""
    t = str(texto or "").strip()
    if clave in _CON_DETALLE and ":" in t:
        return t.split(":", 1)[1].strip()[:120] or None
    if clave == OTROS[0]:
        sin_numeros = re.sub(r"\d+", "#", re.sub(r"\s+", " ", t))  # sin IDs ni líneas
        return sin_numeros[:120] or None
    return None


def resumir_motivos(registros: Iterable[Dict[str, Any]], max_detalle: int = 5) -> Dict[str, Any]:
    """Resume registros normalizados (reporte_mensual.normalizar) por estado y motivo. Pura.

    Devuelve {estado: {"total", "motivos": [{clave, motivo, l1, l2, total, pct, detalle}]}}.
    """
    conteo: Dict[str, Dict[str, Dict[str, Any]]] = {e: {} for e in ESTADOS_CON_MOTIVO}
    for r in registros:
        estado = r.get("Baja Realizada")
        if estado not in conteo:
            continue
        clave = clasificar(r.get("Observaciones"))
        lista = "l1" if str(r.get("Lista", "")).startswith("Lista 1") else "l2"
        fila = conteo[estado].setdefault(clave, {"l1": 0, "l2": 0, "detalle": Counter()})
        fila[lista] += 1
        sub = detalle(r.get("Observaciones"), clave)
        if sub:
            fila["detalle"][sub] += 1

    salida: Dict[str, Any] = {}
    for estado, filas in conteo.items():
        total = sum(f["l1"] + f["l2"] for f in filas.values())
        motivos: List[Dict[str, Any]] = []
        for clave, f in filas.items():
            n = f["l1"] + f["l2"]
            motivos.append({
                "clave": clave,
                "motivo": ETIQUETAS[clave],
                "l1": f["l1"],
                "l2": f["l2"],
                "total": n,
                "pct": round(100 * n / total, 1) if total else 0.0,
                "detalle": [{"texto": t, "total": c} for t, c in f["detalle"].most_common(max_detalle)],
            })
        motivos.sort(key=lambda m: (-m["total"], m["motivo"]))
        salida[estado] = {"total": total, "motivos": motivos}
    return salida
