"""
Azure Function: List Datasets.

Lists all datasets in the ADF factory with optional type filtering.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    List all datasets in the factory.

    Args:
        req: HTTP GET request.
            Query params:
                type (optional): Filter by dataset type.

    Returns:
        JSON response with list of datasets.
        Success: {"success": true, "data": [{"name": str, "type": str, "linked_service": str, "schema": list or null}]}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_list_datasets: Listing datasets.")

    try:
        type_filter = req.params.get("type", "").lower()
        client = ADFClient()
        datasets = await client.list_datasets()

        # Apply type filter if specified
        if type_filter:
            datasets = [d for d in datasets if type_filter in d.get("type", "").lower()]

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": datasets}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_list_datasets: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
