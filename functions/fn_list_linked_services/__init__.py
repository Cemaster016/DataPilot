"""
Azure Function: List Linked Services.

Lists all linked services in the ADF factory with optional type filtering.
Sanitizes response to ensure no secrets are exposed.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    List all linked services in the factory.

    Args:
        req: HTTP GET request.
            Query params:
                type (optional): Filter by type - blob, adls, sql, or all (default).

    Returns:
        JSON response with list of linked services (secrets stripped).
        Success: {"success": true, "data": [{"name": str, "type": str, "description": str, "connection_info": str}]}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_list_linked_services: Listing linked services.")

    try:
        type_filter = req.params.get("type", "all").lower()
        client = ADFClient()
        services = await client.list_linked_services()

        # Apply type filter
        if type_filter != "all":
            type_map = {
                "blob": "AzureBlobStorage",
                "adls": "AzureBlobFS",
                "sql": "AzureSqlDatabase",
            }
            target_type = type_map.get(type_filter, type_filter)
            services = [s for s in services if target_type.lower() in s.get("type", "").lower()]

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": services}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_list_linked_services: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
