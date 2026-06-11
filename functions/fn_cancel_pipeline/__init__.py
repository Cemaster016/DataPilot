"""
Azure Function: Cancel Pipeline.

Cancels a running pipeline run by its run ID.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Cancel a running pipeline.

    Args:
        req: HTTP POST request.
            Body: {"run_id": str}

    Returns:
        JSON response confirming cancellation.
        Success: {"success": true, "data": {"message": "Pipeline run cancelled"}}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_cancel_pipeline: Cancelling pipeline run.")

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
        result = await client.cancel_pipeline_run(run_id)

        if result is None:
            return func.HttpResponse(
                body=json.dumps({
                    "success": False,
                    "error": f"Run ID '{run_id}' not found",
                    "code": 404,
                }),
                status_code=404,
                mimetype="application/json",
            )

        return func.HttpResponse(
            body=json.dumps({
                "success": True,
                "data": {"message": "Pipeline run cancelled"},
            }),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_cancel_pipeline: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
