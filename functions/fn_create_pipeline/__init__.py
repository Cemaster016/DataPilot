"""
Azure Function: Create Pipeline.

Creates a complete copy pipeline in ADF. This is the main pipeline creation
endpoint that orchestrates schema fetching, column mapping, dataset creation,
and pipeline creation in a single call.
"""

import logging
import json
import asyncio

import azure.functions as func

from shared.adf_client import ADFClient
from shared.template_builder import ADFTemplateBuilder
from shared.schema_mapper import SchemaMapper

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Create a complete copy pipeline in ADF.

    Orchestrates the full pipeline creation workflow:
    1. If auto_map_columns: fetch source and sink schemas in parallel
    2. Run SchemaMapper.map_columns() for column mapping
    3. Detect if staging required via template_builder
    4. Build pipeline payload via ADFTemplateBuilder
    5. Create pipeline via adf_client

    Args:
        req: HTTP POST request.
            Body: {
                "pipeline_name": str,
                "source_dataset": str,
                "sink_dataset": str,
                "source_type": str (blob/adls/sql),
                "sink_type": str (blob/adls/sql),
                "auto_map_columns": bool (default true),
                "staging_linked_service": str (required for sql sink),
                "staging_container": str (required for sql sink),
                "description": str (optional)
            }

    Returns:
        JSON response with pipeline creation result.
        Success: {"success": true, "data": {
            "pipeline_name": str,
            "column_mappings": {
                "confirmed_count": int,
                "suggested_count": int,
                "unresolved_count": int,
                "summary": str
            },
            "staging_used": bool,
            "message": str
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_create_pipeline: Creating copy pipeline.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    pipeline_name = body.get("pipeline_name")
    source_dataset = body.get("source_dataset")
    sink_dataset = body.get("sink_dataset")
    source_type = body.get("source_type")
    sink_type = body.get("sink_type")
    auto_map_columns = body.get("auto_map_columns", True)
    staging_linked_service = body.get("staging_linked_service")
    staging_container = body.get("staging_container")
    description = body.get("description", "")

    if not all([pipeline_name, source_dataset, sink_dataset, source_type, sink_type]):
        return func.HttpResponse(
            body=json.dumps({
                "success": False,
                "error": "pipeline_name, source_dataset, sink_dataset, source_type, and sink_type are required",
                "code": 400,
            }),
            status_code=400,
            mimetype="application/json",
        )

    try:
        client = ADFClient()
        column_mappings = None
        mapping_summary = {
            "confirmed_count": 0,
            "suggested_count": 0,
            "unresolved_count": 0,
            "summary": "Column mapping skipped",
        }

        # Step 1 & 2: Fetch schemas and map columns
        if auto_map_columns:
            # Fetch source and sink dataset schemas in parallel
            source_ds, sink_ds = await asyncio.gather(
                client.list_datasets(),
                client.list_datasets(),
            )

            # Extract schema columns from datasets
            source_columns = []
            sink_columns = []

            for ds in source_ds:
                if ds.get("name") == source_dataset and ds.get("schema"):
                    source_columns = [col.get("name", "") for col in ds["schema"]]
                    break

            for ds in sink_ds:
                if ds.get("name") == sink_dataset and ds.get("schema"):
                    sink_columns = [col.get("name", "") for col in ds["schema"]]
                    break

            if source_columns and sink_columns:
                mapper = SchemaMapper()
                mapping_result = mapper.map_columns(source_columns, sink_columns)
                column_mappings = SchemaMapper.build_adf_column_mappings(mapping_result)
                mapping_summary = {
                    "confirmed_count": len(mapping_result["confirmed"]),
                    "suggested_count": len(mapping_result["suggested"]),
                    "unresolved_count": len(mapping_result["unresolved"]),
                    "summary": SchemaMapper.format_summary(mapping_result),
                }

        # Step 3: Detect staging requirement
        staging_required = ADFTemplateBuilder.detect_staging_required(source_type, sink_type)
        staging_settings = None

        if staging_required and staging_linked_service:
            staging_settings = {
                "linked_service": staging_linked_service,
                "container": staging_container or "staging",
            }

        # Step 4: Build pipeline payload
        pipeline_payload = ADFTemplateBuilder.build_copy_pipeline(
            name=pipeline_name,
            source_dataset=source_dataset,
            sink_dataset=sink_dataset,
            source_type=source_type,
            sink_type=sink_type,
            column_mappings=column_mappings,
            staging_settings=staging_settings,
            description=description,
        )

        # Step 5: Create pipeline in ADF
        result = await client.create_pipeline(pipeline_name, pipeline_payload)

        return func.HttpResponse(
            body=json.dumps({
                "success": True,
                "data": {
                    "pipeline_name": pipeline_name,
                    "column_mappings": mapping_summary,
                    "staging_used": staging_required and staging_settings is not None,
                    "message": "Pipeline created. Ready to trigger.",
                },
            }),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_create_pipeline: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
