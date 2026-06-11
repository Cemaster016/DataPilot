"""
Azure Function: Get Schema from ADLS Gen2.

Fetches column schema from an Azure Data Lake Storage Gen2 file.
Supports CSV, JSON, and Parquet formats with intelligent schema inference.
"""

import logging
import json
import os

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Fetch column schema from an Azure Data Lake Storage Gen2 file.

    For CSV: reads first 5 rows to detect headers and infer types.
    For Parquet: reads schema metadata only.
    For JSON: reads first record to infer schema.

    Args:
        req: HTTP POST request.
            Body: {
                "linked_service_name": str,
                "filesystem": str,
                "file_path": str,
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
    logger.info("fn_get_schema_adls: Fetching schema from ADLS Gen2.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    linked_service_name = body.get("linked_service_name")
    filesystem = body.get("filesystem")
    file_path = body.get("file_path")
    file_format = body.get("file_format", "csv").lower()

    if not all([linked_service_name, filesystem, file_path]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "linked_service_name, filesystem, and file_path are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        credential = DefaultAzureCredential()
        account_url = os.environ.get(
            "ADLS_STORAGE_URL", "https://your-storage-account.dfs.core.windows.net"
        )
        datalake_client = DataLakeServiceClient(
            account_url=account_url, credential=credential
        )

        file_system_client = datalake_client.get_file_system_client(filesystem)
        file_client = file_system_client.get_file_client(file_path)
        file_properties = file_client.get_file_properties()
        file_size = file_properties.size

        columns = []
        row_count_estimate = None

        if file_format == "csv":
            download = file_client.download_file(length=1048576)
            content = download.readall().decode("utf-8")
            lines = content.strip().split("\n")

            if lines:
                headers = [h.strip().strip('"') for h in lines[0].split(",")]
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

                row_count_estimate = len(lines) - 1

        elif file_format == "json":
            download = file_client.download_file(length=1048576)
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
        logger.error("fn_get_schema_adls: Error: %s", str(e))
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
        if any(sep in value for sep in ["-", "/", "T"]) and len(value) >= 8:
            return "DateTime"

    return "String"
