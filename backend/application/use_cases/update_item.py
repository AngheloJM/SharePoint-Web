import logging
import os
from typing import Any, Dict

from application.use_cases.get_filtered_items import GetFilteredItemsUseCase
from domain.ports.sharepoint_writer import SharePointWriter

logger = logging.getLogger(__name__)
# Campos editables desde el dashboard y, para los de tipo "choice", sus valores válidos.
# (Confirmados contra Graph /lists/{id}/columns). "Observaciones" es texto libre.
CHOICE_VALIDOS = {
    "eBajaRealizada": {
        "Baja Procesada",
        "Baja Observada",
        "Baja Desestimada",
        "Baja Realizada por Otro Canal",
    },
    "eDeudaPendiente": {"Con Deuda", "Sin Deuda"},
}
CAMPOS_PERMITIDOS = set(CHOICE_VALIDOS) | {"Observaciones"}
# Por lista: variable de entorno con su ID y campos editables. En Lista 2 solo la observación.
LISTAS_EDITABLES = {
    "l1": ("SP_LIST_ID", CAMPOS_PERMITIDOS),
    "l2": ("SP_LIST_ID_2", {"Observaciones"}),
}


class ValidacionError(Exception):
    """Campos o valores no permitidos para la edición."""
    pass


class UpdateItemUseCase:
    def __init__(self, writer: SharePointWriter):
        self.writer = writer

    def execute(self, item_id: str, fields: Dict[str, Any], lista: str = "l1") -> Dict[str, Any]:
        if lista not in LISTAS_EDITABLES:
            raise ValidacionError(f"Lista inválida: '{lista}'. Usa l1 o l2.")
        env_lista, permitidos = LISTAS_EDITABLES[lista]
        if not fields:
            raise ValidacionError("No se enviaron campos para actualizar.")

        # 1. Whitelist: rechazar cualquier campo fuera de los permitidos
        no_permitidos = set(fields) - permitidos
        if no_permitidos:
            raise ValidacionError(
                f"Campos no permitidos en Lista {lista[-1]}: {', '.join(sorted(no_permitidos))}. "
                f"Solo se pueden editar: {', '.join(sorted(permitidos))}."
            )

        # 2. Validar valores de los campos tipo choice (los vacíos limpian el campo)
        for campo, validos in CHOICE_VALIDOS.items():
            if campo in fields:
                valor = fields[campo]
                if valor not in (None, "") and valor not in validos:
                    raise ValidacionError(
                        f"Valor inválido para {campo}: '{valor}'. "
                        f"Valores válidos: {', '.join(sorted(validos))}."
                    )

        # 3. Resolver la lista
        list_id = os.getenv(env_lista)
        if not list_id:
            raise ValidacionError(f"{env_lista} no está configurado.")

        # 4. Escribir en SharePoint
        resultado = self.writer.update_item_fields(list_id, item_id, fields)

        # 5. Invalidar el caché de lectura para que el dashboard refleje el cambio
        GetFilteredItemsUseCase._cache.clear()
        logger.info("🧹 Caché de lectura invalidado tras la edición.")

        return resultado
