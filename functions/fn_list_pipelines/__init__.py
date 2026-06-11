"""
Azure Function: List Pipelines.

Lists all pipelines in the configured ADF factory.
Supports optional factory_name query parameter override.
"""

import logging
import json
import os

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    List all pipelines in the configured ADF factory.

    Args:
        req: HTTP GET request.
            Query params:
                factory_name (optional): Override the default factory name.

    Returns:
        JSON response with list of pipelines.
        Success: {"success": true, "data": [{"name": str, "description": str, "activities_count": int}]}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_list_pipelines: Listing pipelines.")

    try:
        factory_name = req.params.get("factory_name")
        client = ADFClient(factory_name=factory_name) if factory_name else ADFClient()

        pipelines = await client.list_pipelines()

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": pipelines}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_list_pipelines: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
