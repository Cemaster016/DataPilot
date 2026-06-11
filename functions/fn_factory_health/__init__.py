"""
Azure Function: Factory Health Report.

Generates a factory-wide health report with pipeline run statistics.
Used by Copilot Studio for morning briefings and on-demand health checks.
"""

import logging
import json

import azure.functions as func

from shared.adf_client import ADFClient

logger = logging.getLogger(__name__)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Generate a factory-wide health report.

    Fetches pipeline run data and produces summary statistics including
    success rate, top failing pipelines, and slowest pipelines.

    Args:
        req: HTTP POST request.
            Body: {
                "days": int (default 7, max 30),
                "include_activity_details": bool (default false)
            }

    Returns:
        JSON response with health report.
        Success: {"success": true, "data": {
            "factory_name": str,
            "report_period": str,
            "summary": {
                "total_runs": int, "succeeded": int,
                "failed": int, "cancelled": int,
                "success_rate_pct": float
            },
            "top_failing_pipelines": [...],
            "slowest_pipelines": [...],
            "recommendation": str
        }}
        Error: {"success": false, "error": str, "code": int}
    """
    logger.info("fn_factory_health: Generating health report.")

    try:
        body = req.get_json()
    except ValueError:
        body = {}

    days = body.get("days", 7)
    days = min(max(days, 1), 30)

    try:
        client = ADFClient()
        health_report = await client.get_factory_health(days=days)

        return func.HttpResponse(
            body=json.dumps({"success": True, "data": health_report}),
            status_code=200,
            mimetype="application/json",
        )

    except Exception as e:
        logger.error("fn_factory_health: Error: %s", str(e))
        return func.HttpResponse(
            body=json.dumps({"success": False, "error": str(e), "code": 500}),
            status_code=500,
            mimetype="application/json",
        )
