"""
Azure Function: Create SQL Dataset.

Creates an Azure SQL / Synapse dataset in ADF using the template builder.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient
from shared.template_builder import ADFTemplateBuilder

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Create an Azure SQL / Synapse dataset in ADF.

    Args:
        req: HTTP POST request.
            Body: {
                "dataset_name": str,
                "linked_service_name": str,
                "schema_name": str,
                "table_name": str
            }

    Returns:
        JSON response confirming dataset creation.
        Success: {"success": true, "data": {
            "dataset_name": str, "type": str, "message": str
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_create_dataset_sql: Creating SQL dataset.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    dataset_name = body.get("dataset_name")
    linked_service_name = body.get("linked_service_name")
    schema_name = body.get("schema_name")
    table_name = body.get("table_name")

    if not all([dataset_name, linked_service_name, schema_name, table_name]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "dataset_name, linked_service_name, schema_name, and table_name are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        payload = ADFTemplateBuilder.build_sql_dataset(
            name=dataset_name,
            linked_service=linked_service_name,
            schema_name=schema_name,
            table_name=table_name,
        )

        client = ADFClient()
        result = await client.create_dataset(dataset_name, payload)

        return func.HttpResponse(
            body=json.dumps({
                "success": True,
                "data": {
                    "dataset_name": dataset_name,
                    "type": "AzureSqlTable",
                    "message": "Dataset created successfully",
                },
            }),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_create_dataset_sql: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
