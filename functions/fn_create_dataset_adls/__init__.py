"""
Azure Function: Create ADLS Gen2 Dataset.

Creates an Azure Data Lake Storage Gen2 dataset in ADF using the template builder.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient
from shared.template_builder import ADFTemplateBuilder

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Create an ADLS Gen2 dataset in ADF.

    Args:
        req: HTTP POST request.
            Body: {
                "dataset_name": str,
                "linked_service_name": str,
                "filesystem": str,
                "folder_path": str,
                "file_name": str (optional),
                "file_format": str (csv/json/parquet/avro)
            }

    Returns:
        JSON response confirming dataset creation.
        Success: {"success": true, "data": {
            "dataset_name": str, "type": str, "message": str
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_create_dataset_adls: Creating ADLS Gen2 dataset.")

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
    filesystem = body.get("filesystem")
    folder_path = body.get("folder_path", "")
    file_name = body.get("file_name")
    file_format = body.get("file_format", "csv")

    if not all([dataset_name, linked_service_name, filesystem]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "dataset_name, linked_service_name, and filesystem are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        payload = ADFTemplateBuilder.build_adls_dataset(
            name=dataset_name,
            linked_service=linked_service_name,
            filesystem=filesystem,
            folder_path=folder_path,
            file_name=file_name,
            file_format=file_format,
        )

        client = ADFClient()
        result = await client.create_dataset(dataset_name, payload)

        dataset_type = ADFTemplateBuilder.FORMAT_TYPE_MAP.get(file_format.lower(), "DelimitedText")

        return func.HttpResponse(
            body=json.dumps({
                "success": True,
                "data": {
                    "dataset_name": dataset_name,
                    "type": dataset_type,
                    "message": "Dataset created successfully",
                },
            }),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_create_dataset_adls: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
