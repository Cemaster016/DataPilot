"""
Azure Function: Get Pipeline Status.

Retrieves the status of a specific pipeline run including activity-level details.
Uses asyncio.gather for parallel fetching of run status and activity runs.
"""

import logging
import json
import asyncio

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Get the status of a specific pipeline run with activity details.

    Args:
        req: HTTP POST request.
            Body: {"run_id": str}

    Returns:
        JSON response with run status and activities.
        Success: {"success": true, "data": {
            "run_id": str, "pipeline_name": str, "status": str,
            "start_time": str, "end_time": str, "duration_seconds": int,
            "error": str or null, "activities": [{"name": str, "status": str, "error": str}]
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_get_pipeline_status: Getting pipeline run status.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    run_id = body.get("run_id")
    if not run_id:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "run_id is required", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    try:
        client = ADFClient()

        # Fetch run status and activity runs in parallel
        run_status, activities = await asyncio.gather(
            client.get_pipeline_run(run_id),
            client.get_activity_runs(run_id),
        )

        if run_status is None:
            return func.HttpResponse(
                body=json.dumps({"success": False, "error": f"Run ID '{run_id}' not found", "code": 404}),
                status_code=404,
                mimetype="application/json",
            )

        # Format activity details
        activity_summary = [
            {
                "name": a.get("name"),
                "status": a.get("status"),
                "error": a.get("error_message") or None,
            }
            for a in activities
        ]

        result = {
            **run_status,
            "activities": activity_summary,
        }

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": result}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_get_pipeline_status: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
