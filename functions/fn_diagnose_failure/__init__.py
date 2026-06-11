"""
Azure Function: Diagnose Pipeline Failure.

Performs root cause analysis for a failed pipeline run.
Returns structured diagnosis with human-readable error explanations
and recommended actions for Copilot Studio to present in plain English.
"""

import logging
import json
import asyncio

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)

# Error code to human-readable fix mapping
ERROR_CODE_FIXES = {
    "UserErrorInvalidDataRead": "Check source file format and encoding",
    "UserErrorStorageOperationFailed": "Verify linked service credentials and storage account access",
    "UserErrorConnectionFailed": "Check network and firewall rules — ensure ADF can reach the source",
    "SystemError": "Transient Azure error — retry the pipeline",
    "UserErrorSqlExecutionFailed": "Check SQL query syntax and permissions",
    "UserErrorFileSizeLimitExceeded": "Split source file into smaller chunks",
    "UserErrorFileNotFound": "Verify source file path and confirm file exists",
    "UserErrorColumnCountMismatch": "Source and sink schemas have different column counts — check mappings",
    "UserErrorInvalidConnection": "Connection string or credentials are invalid — check Key Vault secrets",
    "UserErrorResourceNotFound": "The specified resource does not exist — verify names and paths",
    "UserErrorDataTypeNotSupported": "Data type conversion failed — check column type compatibility",
    "UserErrorDuplicateColumnName": "Duplicate column names detected — rename columns in source or mapping",
}


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Root cause analysis for a failed pipeline run.

    Fetches pipeline run details and activity runs, identifies the failed
    activity, and provides a human-readable diagnosis with recommended actions.

    Args:
        req: HTTP POST request.
            Body: {
                "run_id": str,
                "pipeline_name": str (optional — for context)
            }

    Returns:
        JSON response with diagnosis.
        Success: {"success": true, "data": {
            "run_id": str,
            "pipeline_name": str,
            "status": "Failed",
            "failed_at": str,
            "duration_before_failure_seconds": int,
            "failed_activity": {
                "name": str, "type": str,
                "error_code": str, "error_message": str,
                "suggested_fix": str
            },
            "root_cause_summary": str,
            "recommended_actions": [str]
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_diagnose_failure: Diagnosing pipeline failure.")

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "Invalid JSON body", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    run_id = body.get("run_id")
    pipeline_name = body.get("pipeline_name", "")

    if not run_id:
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": "run_id is required", "code": 400}),
            status_code=400,
            mimetype="application/json",
        )

    try:
        client = ADFClient()

        # Fetch pipeline run and activity runs in parallel
        run_status, activities = await asyncio.gather(
            client.get_pipeline_run(run_id),
            client.get_activity_runs(run_id),
        )

        if run_status is None:
            return func.HttpResponse(
                body=json.dumps({
                    "success": False,
                    "error": f"Run ID '{run_id}' not found",
                    "code": 404,
                }),
                status_code=404,
                mimetype="application/json",
            )

        pipeline_name = pipeline_name or run_status.get("pipeline_name", "Unknown")

        # Find the failed activity
        failed_activity = None
        for activity in activities:
            if activity.get("status") == "Failed":
                failed_activity = activity
                break

        # Build diagnosis
        error_code = ""
        error_message = ""
        suggested_fix = "Review the error details and check pipeline configuration"
        activity_info = {"name": "Unknown", "type": "Unknown", "error_code": "", "error_message": "", "suggested_fix": ""}

        if failed_activity:
            error_code = failed_activity.get("error_code", "")
            error_message = failed_activity.get("error_message", "")
            suggested_fix = ERROR_CODE_FIXES.get(
                error_code,
                "Review the error details and check pipeline configuration"
            )
            activity_info = {
                "name": failed_activity.get("name", "Unknown"),
                "type": failed_activity.get("type", "Unknown"),
                "error_code": error_code,
                "error_message": error_message,
                "suggested_fix": suggested_fix,
            }

        # Build recommended actions
        recommended_actions = [suggested_fix]
        if error_code in ("UserErrorConnectionFailed", "UserErrorInvalidConnection"):
            recommended_actions.extend([
                "Verify firewall rules allow ADF outbound IP range",
                "Check if maintenance window was active at the time of failure",
                "Test connection from ADF integration runtime",
            ])
        elif error_code in ("UserErrorStorageOperationFailed", "UserErrorFileNotFound"):
            recommended_actions.extend([
                "Verify the file path and container name are correct",
                "Check if the file was moved or deleted before the pipeline ran",
                "Confirm storage account access keys are current",
            ])
        elif error_code == "SystemError":
            recommended_actions.extend([
                "This is typically a transient error",
                "Retry the pipeline — it should succeed on the next attempt",
                "If persistent, check Azure Service Health for outages",
            ])

        # Root cause summary
        root_cause = f"Activity '{activity_info['name']}' failed with error: {error_message}"
        if not error_message:
            root_cause = f"Pipeline failed but no specific error message was captured"

        result = {
            "run_id": run_id,
            "pipeline_name": pipeline_name,
            "status": "Failed",
            "failed_at": run_status.get("end_time", "Unknown"),
            "duration_before_failure_seconds": run_status.get("duration_seconds", 0),
            "failed_activity": activity_info,
            "root_cause_summary": root_cause,
            "recommended_actions": recommended_actions,
        }

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": result}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_diagnose_failure: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
