"""
Azure Function: Trigger Pipeline.

Triggers a pipeline run with optional parameters.
Returns the run ID for subsequent status monitoring.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Trigger a pipeline run with optional parameters.

    Args:
        req: HTTP POST request.
            Body: {
                "pipeline_name": str (required),
                "parameters": dict (optional, default {})
            }

    Returns:
        JSON response with run ID.
        Success: {"success": true, "data": {"run_id": str, "pipeline_name": str, "message": str}}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_trigger_pipeline: Triggering pipeline.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    pipeline_name = body.get("pipeline_name")
    if not pipeline_name:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "pipeline_name is required", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    parameters = body.get("parameters", {})

    try:
        client = ADFClient()
        result = await client.trigger_pipeline(pipeline_name, parameters)

        if result is None:
            return func.HttpResponse(
                body=json.dumps({
                    "success": False,
                    "error": f"Pipeline '{pipeline_name}' not found",
                    "code": 404,
                }),
                status_code=404,
                mimetype="application/json",
            )

        return func.HttpResponse(
            body=json.dumps({
                "success": True,
                "data": {
                    "run_id": result.get("run_id"),
                    "pipeline_name": pipeline_name,
                    "message": "Pipeline triggered successfully",
                },
            }),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_trigger_pipeline: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
