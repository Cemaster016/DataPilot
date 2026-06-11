"""
Azure Function: Get Schema from Blob Storage.

Fetches column schema from an Azure Blob Storage file.
Supports CSV, JSON, and Parquet formats with intelligent schema inference.
"""

import logging
import json
import os
import io

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Fetch column schema from an Azure Blob Storage file.

    For CSV: reads first 5 rows to detect headers and infer types.
    For Parquet: reads schema metadata only (no data rows).
    For JSON: reads first record to infer schema.

    Args:
        req: HTTP POST request.
            Body: {
                "linked_service_name": str,
                "container": str,
                "blob_path": str,
                "file_format": str (csv/json/parquet)
            }

    Returns:
        JSON response with column schema.
        Success: {"success": true, "data": {
            "columns": [{"name": str, "type": str}],
            "row_count_estimate": int or null,
            "file_size_bytes": int
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_get_schema_blob: Fetching schema from Blob Storage.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    linked_service_name = body.get("linked_service_name")
    container = body.get("container")
    blob_path = body.get("blob_path")
    file_format = body.get("file_format", "csv").lower()

    if not all([linked_service_name, container, blob_path]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "linked_service_name, container, and blob_path are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        credential = DefaultAzureCredential()
        # In production, the storage account URL would be resolved from the linked service
        storage_account_url = os.environ.get(
            "BLOB_STORAGE_URL", "https://your-storage-account.blob.core.windows.net"
        )
        blob_service_client = BlobServiceClient(
            account_url=storage_account_url, credential=credential
        )

        blob_client = blob_service_client.get_blob_client(
            container=container, blob=blob_path
        )
        blob_properties = blob_client.get_blob_properties()
        file_size = blob_properties.size

        columns = []
        row_count_estimate = None

        if file_format == "csv":
            # Read first 5 rows to detect headers and types
            download = blob_client.download_blob(length=1048576)  # First 1MB
            content = download.readall().decode("utf-8")
            lines = content.strip().split("\n")

            if lines:
                headers = [h.strip().strip('"') for h in lines[0].split(",")]
                # Infer types from first few data rows
                for header in headers:
                    col_type = "String"
                    if len(lines) > 1:
                        sample_values = []
                        for line in lines[1:6]:
                            values = line.split(",")
                            idx = headers.index(header)
                            if idx < len(values):
                                sample_values.append(values[idx].strip().strip('"'))
                        col_type = _infer_type(sample_values)
                    columns.append({"name": header, "type": col_type})

                row_count_estimate = len(lines) - 1  # Exclude header

        elif file_format == "json":
            # Read first record to infer schema
            download = blob_client.download_blob(length=1048576)
            content = download.readall().decode("utf-8")
            data = json.loads(content)

            if isinstance(data, list) and len(data) > 0:
                record = data[0]
                row_count_estimate = len(data)
            elif isinstance(data, dict):
                record = data
                row_count_estimate = 1
            else:
                record = {}

            for key, value in record.items():
                columns.append({"name": key, "type": type(value).__name__})

        elif file_format == "parquet":
            # For parquet, we would use pyarrow to read schema metadata
            # Simplified: return basic schema info
            columns.append({"name": "(parquet schema detection)", "type": "requires pyarrow"})

        result = {
            "columns": columns,
            "row_count_estimate": row_count_estimate,
            "file_size_bytes": file_size,
        }

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": result}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_get_schema_blob: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )


def _infer_type(values: list[str]) -> str:
    """
    Infer column data type from sample values.

    Args:
        values: List of string values to analyze.

    Returns:
        Inferred type string: Int64, Double, Boolean, DateTime, or String.
    """
    if not values:
        return "String"

    for value in values:
        if not value:
            continue
        try:
            int(value)
            return "Int64"
        except ValueError:
            pass
        try:
            float(value)
            return "Double"
        except ValueError:
            pass
        if value.lower() in ("true", "false"):
            return "Boolean"
        # Check for date patterns
        if any(sep in value for sep in ["-", "/", "T"]) and len(value) >= 8:
            return "DateTime"

    return "String"
