"""
Azure Function: List ADF Factories.

Lists all Azure Data Factory instances in the configured subscription.
Used by Copilot Studio to discover available factories.
"""

import logging
import json
import os

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    List all ADF factories in the subscription.

    Args:
        req: HTTP GET request. No parameters required.

    Returns:
        JSON response with list of factories containing name, location, and ID.
        Success: {"success": true, "data": [{"name": str, "location": str, "id": str}]}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_list_factories: Listing ADF factories in subscription.")

    try:
        client = ADFClient()
        factories = await client.list_factories()

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": factories}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_list_factories: Error listing factories: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
