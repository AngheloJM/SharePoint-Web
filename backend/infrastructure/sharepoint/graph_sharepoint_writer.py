import logging
import os
from typing import Any, Dict

import requests
from dotenv import load_dotenv

from domain.ports.sharepoint_writer import SharePointPermissionError, SharePointWriter
from infrastructure.auth.graph_auth import get_access_token

logger = logging.getLogger(__name__)
load_dotenv()


class GraphSharePointWriter(SharePointWriter):

    def update_item_fields(
        self,
        list_id: str,
        item_id: str,
        fields: Dict[str, Any],
    ) -> Dict[str, Any]:
        token = get_access_token()
        site_id = os.getenv("SP_SITE_ID")

        url = (
            f"https://graph.microsoft.com/v1.0/"
            f"sites/{site_id}/lists/{list_id}/items/{item_id}/fields"
        )

        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        logger.info(f"✏️ PATCH item {item_id} en lista {list_id}: {fields}")
        response = requests.patch(url, headers=headers, json=fields, timeout=30)

        # 403 = falta el permiso de aplicación Sites.ReadWrite.All (consentimiento admin)
        if response.status_code == 403:
            logger.warning(f"🚫 403 al escribir: {response.text}")
            raise SharePointPermissionError(
                "La aplicación no tiene permiso de escritura en SharePoint. "
                "Se requiere el permiso 'Sites.ReadWrite.All' (aplicación) con "
                "consentimiento de administrador en Azure."
            )

        try:
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            tiene_respuesta = hasattr(e, "response") and e.response is not None
            detalle = getattr(e.response, "text", "") if tiene_respuesta else ""
            logger.error(f"❌ Error al escribir item {item_id}: {e} | {detalle}")
            raise

        data = response.json()
        logger.info(f"✅ Item {item_id} actualizado.")
        return data
