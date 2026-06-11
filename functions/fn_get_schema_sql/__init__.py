"""
Azure Function: Get Schema from SQL.

Fetches column schema from an Azure SQL or Synapse table using
INFORMATION_SCHEMA.COLUMNS. Connection string retrieved from Key Vault.
"""

import logging
import json
import os

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
import pyodbc

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Fetch column schema from an Azure SQL or Synapse table.

    Uses INFORMATION_SCHEMA.COLUMNS to retrieve column metadata.
    Connection string is retrieved from Azure Key Vault using
    the linked service name as the secret name.

    Args:
        req: HTTP POST request.
            Body: {
                "linked_service_name": str,
                "schema_name": str,
                "table_name": str
            }

    Returns:
        JSON response with column schema.
        Success: {"success": true, "data": {
            "columns": [{"name": str, "type": str, "nullable": bool, "max_length": int}],
            "primary_keys": [str],
            "row_count_estimate": int
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_get_schema_sql: Fetching schema from SQL.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    linked_service_name = body.get("linked_service_name")
    schema_name = body.get("schema_name")
    table_name = body.get("table_name")

    if not all([linked_service_name, schema_name, table_name]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "linked_service_name, schema_name, and table_name are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        # Retrieve connection string from Key Vault
        key_vault_url = os.environ.get("KEY_VAULT_URL")
        credential = DefaultAzureCredential()
        secret_client = SecretClient(vault_url=key_vault_url, credential=credential)
        connection_string = secret_client.get_secret(
            f"sql-connection-{linked_service_name}"
        ).value

        # Query INFORMATION_SCHEMA for column metadata
        columns = []
        primary_keys = []
        row_count_estimate = 0

        conn = pyodbc.connect(connection_string)
        cursor = conn.cursor()

        # Get columns
        cursor.execute(
            """
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
            ORDER BY ORDINAL_POSITION
            """,
            schema_name,
            table_name,
        )

        for row in cursor.fetchall():
            columns.append({
                "name": row[0],
                "type": row[1],
                "nullable": row[2] == "YES",
                "max_length": row[3] if row[3] else None,
            })

        # Get primary keys
        cursor.execute(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
            AND CONSTRAINT_NAME LIKE 'PK_%'
            ORDER BY ORDINAL_POSITION
            """,
            schema_name,
            table_name,
        )
        primary_keys = [row[0] for row in cursor.fetchall()]

        # Estimate row count
        cursor.execute(
            f"SELECT SUM(rows) FROM sys.partitions "
            f"WHERE object_id = OBJECT_ID('{schema_name}.{table_name}') "
            f"AND index_id IN (0, 1)"
        )
        count_row = cursor.fetchone()
        row_count_estimate = count_row[0] if count_row and count_row[0] else 0

        cursor.close()
        conn.close()

        result = {
            "columns": columns,
            "primary_keys": primary_keys,
            "row_count_estimate": row_count_estimate,
        }

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": result}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_get_schema_sql: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
