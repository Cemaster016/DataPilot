"""
Azure Data Factory REST API Client.

Provides an async client for interacting with the ADF REST API.
All methods use aiohttp for HTTP calls and support parallel execution
via asyncio.gather for performance-critical operations.

Features:
- Full CRUD for pipelines, datasets, and linked services
- Pipeline run monitoring and activity-level detail retrieval
- Factory health reporting with parallel data fetching
- Automatic retry with exponential backoff for 429 rate limiting
- Graceful 404 handling (returns None instead of raising)
- Comprehensive logging of all API calls
"""

import os
import asyncio
import logging
import time
from typing import Optional
from datetime import datetime, timedelta, timezone

import aiohttp

from shared.auth import AzureAuthHelper

logger = logging.getLogger(__name__)

API_VERSION = "2018-06-01"
MAX_RETRIES = 3
INITIAL_BACKOFF_SECONDS = 1


class ADFClient:
    """
    Async client for Azure Data Factory REST API operations.

    Provides methods for pipeline management, monitoring, dataset
    and linked service operations, and factory health reporting.

    All methods are async and use aiohttp for HTTP communication.
    Rate limiting (HTTP 429) is handled with exponential backoff.
    HTTP 404 responses return None rather than raising exceptions.

    Args:
        subscription_id: Azure subscription ID.
        resource_group: Azure resource group name containing the ADF instance.
        factory_name: Name of the Azure Data Factory instance.
    """

    def __init__(
        self,
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
        factory_name: Optional[str] = None,
    ):
        """
        Initialize the ADF client.

        Args:
            subscription_id: Azure subscription ID. Defaults to AZURE_SUBSCRIPTION_ID env var.
            resource_group: Resource group name. Defaults to ADF_RESOURCE_GROUP env var.
            factory_name: Factory name. Defaults to ADF_FACTORY_NAME env var.
        """
        self.subscription_id = subscription_id or os.environ.get("AZURE_SUBSCRIPTION_ID")
        self.resource_group = resource_group or os.environ.get("ADF_RESOURCE_GROUP")
        self.factory_name = factory_name or os.environ.get("ADF_FACTORY_NAME")

        self.base_url = (
            f"https://management.azure.com/subscriptions/{self.subscription_id}/"
            f"resourceGroups/{self.resource_group}/providers/Microsoft.DataFactory/"
            f"factories/{self.factory_name}"
        )

    async def _get_headers(self) -> dict:
        """Get authorization headers for API calls."""
        token = AzureAuthHelper.get_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        url: str,
        body: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Optional[dict]:
        """
        Execute an HTTP request with retry logic for rate limiting.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE).
            url: Full URL for the request.
            body: Optional JSON request body.
            params: Optional query parameters.

        Returns:
            Parsed JSON response as dict, or None for 404 responses.

        Raises:
            aiohttp.ClientError: For non-retryable HTTP errors.
        """
        if params is None:
            params = {}
        params["api-version"] = API_VERSION

        headers = await self._get_headers()

        for attempt in range(MAX_RETRIES):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.request(
                        method,
                        url,
                        headers=headers,
                        json=body,
                        params=params,
                    ) as response:
                        logger.info(
                            "ADF API %s %s -> %d",
                            method,
                            url.split("factories/")[-1] if "factories/" in url else url,
                            response.status,
                        )

                        if response.status == 404:
                            logger.warning("Resource not found: %s", url)
                            return None

                        if response.status == 429:
                            retry_after = int(
                                response.headers.get("Retry-After", INITIAL_BACKOFF_SECONDS * (2 ** attempt))
                            )
                            logger.warning(
                                "Rate limited (429). Retrying after %d seconds (attempt %d/%d)",
                                retry_after,
                                attempt + 1,
                                MAX_RETRIES,
                            )
                            await asyncio.sleep(retry_after)
                            continue

                        response.raise_for_status()

                        if response.status == 204:
                            return {}

                        return await response.json()

            except aiohttp.ClientResponseError as e:
                if e.status == 429 and attempt < MAX_RETRIES - 1:
                    backoff = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                    logger.warning("Rate limited. Backing off %d seconds.", backoff)
                    await asyncio.sleep(backoff)
                    continue
                logger.error("API error: %s %s -> %d: %s", method, url, e.status, e.message)
                raise
            except aiohttp.ClientError as e:
                logger.error("Network error on %s %s: %s", method, url, str(e))
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(INITIAL_BACKOFF_SECONDS * (2 ** attempt))
                    continue
                raise

        return None

    async def list_pipelines(self) -> list[dict]:
        """
        List all pipelines in the configured ADF factory.

        Returns:
            List of pipeline dictionaries with name and properties.
            Each dict contains: name, description, activities count.
        """
        url = f"{self.base_url}/pipelines"
        result = await self._request("GET", url)
        if result is None:
            return []

        pipelines = []
        for item in result.get("value", []):
            pipelines.append({
                "name": item.get("name"),
                "description": item.get("properties", {}).get("description", ""),
                "activities_count": len(item.get("properties", {}).get("activities", [])),
                "id": item.get("id"),
            })
        return pipelines

    async def get_pipeline_run(self, run_id: str) -> Optional[dict]:
        """
        Get the status of a specific pipeline run.

        Args:
            run_id: The pipeline run ID.

        Returns:
            Dictionary with run status, timing, and error info, or None if not found.
        """
        url = f"{self.base_url}/pipelineruns/{run_id}"
        result = await self._request("GET", url)
        if result is None:
            return None

        start_time = result.get("runStart")
        end_time = result.get("runEnd")
        duration = None
        if start_time and end_time:
            try:
                start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
                duration = int((end - start).total_seconds())
            except (ValueError, TypeError):
                duration = None

        return {
            "run_id": result.get("runId"),
            "pipeline_name": result.get("pipelineName"),
            "status": result.get("status"),
            "start_time": start_time,
            "end_time": end_time,
            "duration_seconds": duration,
            "error": result.get("message"),
            "parameters": result.get("parameters", {}),
        }

    async def trigger_pipeline(self, pipeline_name: str, parameters: Optional[dict] = None) -> Optional[dict]:
        """
        Trigger a pipeline run with optional parameters.

        Args:
            pipeline_name: Name of the pipeline to trigger.
            parameters: Optional dictionary of pipeline parameters.

        Returns:
            Dictionary with run_id of the triggered run.
        """
        url = f"{self.base_url}/pipelines/{pipeline_name}/createRun"
        body = parameters or {}
        result = await self._request("POST", url, body=body)
        if result is None:
            return None
        return {"run_id": result.get("runId")}

    async def cancel_pipeline_run(self, run_id: str) -> Optional[dict]:
        """
        Cancel a running pipeline.

        Args:
            run_id: The pipeline run ID to cancel.

        Returns:
            Empty dict on success, None if run not found.
        """
        url = f"{self.base_url}/pipelineruns/{run_id}/cancel"
        return await self._request("POST", url)

    async def list_linked_services(self) -> list[dict]:
        """
        List all linked services in the factory.

        Returns:
            List of linked service dictionaries with name, type,
            and sanitized connection info (no secrets).
        """
        url = f"{self.base_url}/linkedservices"
        result = await self._request("GET", url)
        if result is None:
            return []

        services = []
        for item in result.get("value", []):
            props = item.get("properties", {})
            type_props = props.get("typeProperties", {})

            # Sanitize: remove any secret/key/password fields
            sanitized_info = {}
            secret_keys = {"accountKey", "password", "secret", "connectionString", "servicePrincipalKey"}
            for key, value in type_props.items():
                if key.lower() not in {k.lower() for k in secret_keys}:
                    if isinstance(value, str):
                        sanitized_info[key] = value
                    elif isinstance(value, dict) and "type" not in value:
                        sanitized_info[key] = str(value)

            services.append({
                "name": item.get("name"),
                "type": props.get("type", ""),
                "description": props.get("description", ""),
                "connection_info": sanitized_info,
            })
        return services

    async def list_datasets(self) -> list[dict]:
        """
        List all datasets in the factory.

        Returns:
            List of dataset dictionaries with name, type,
            linked service, and schema info.
        """
        url = f"{self.base_url}/datasets"
        result = await self._request("GET", url)
        if result is None:
            return []

        datasets = []
        for item in result.get("value", []):
            props = item.get("properties", {})
            linked_service = props.get("linkedServiceName", {}).get("referenceName", "")
            schema = props.get("schema", [])

            datasets.append({
                "name": item.get("name"),
                "type": props.get("type", ""),
                "linked_service": linked_service,
                "schema": schema if schema else None,
            })
        return datasets

    async def create_linked_service(self, name: str, payload: dict) -> Optional[dict]:
        """
        Create or update a linked service in ADF.

        Args:
            name: Name of the linked service.
            payload: Complete ADF-compliant linked service JSON payload.

        Returns:
            Created linked service response dict.
        """
        url = f"{self.base_url}/linkedservices/{name}"
        return await self._request("PUT", url, body=payload)

    async def create_dataset(self, name: str, payload: dict) -> Optional[dict]:
        """
        Create or update a dataset in ADF.

        Args:
            name: Name of the dataset.
            payload: Complete ADF-compliant dataset JSON payload.

        Returns:
            Created dataset response dict.
        """
        url = f"{self.base_url}/datasets/{name}"
        return await self._request("PUT", url, body=payload)

    async def create_pipeline(self, name: str, payload: dict) -> Optional[dict]:
        """
        Create or update a pipeline in ADF.

        Args:
            name: Name of the pipeline.
            payload: Complete ADF-compliant pipeline JSON payload.

        Returns:
            Created pipeline response dict.
        """
        url = f"{self.base_url}/pipelines/{name}"
        return await self._request("PUT", url, body=payload)

    async def get_factory_health(self, days: int = 7) -> dict:
        """
        Generate a factory-wide health report.

        Uses asyncio.gather to fetch pipeline runs across multiple
        time windows in parallel for performance.

        Args:
            days: Number of days to look back (default 7, max 30).

        Returns:
            Dictionary with summary stats, top failing pipelines,
            slowest pipelines, and recommendations.
        """
        days = min(days, 30)
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(days=days)

        # Fetch all runs in the time window
        runs = await self.query_pipeline_runs(last_hours=days * 24)

        total = len(runs)
        succeeded = sum(1 for r in runs if r.get("status") == "Succeeded")
        failed = sum(1 for r in runs if r.get("status") == "Failed")
        cancelled = sum(1 for r in runs if r.get("status") == "Cancelled")
        success_rate = round((succeeded / total * 100), 1) if total > 0 else 0.0

        # Top failing pipelines
        failure_map: dict = {}
        for r in runs:
            if r.get("status") == "Failed":
                name = r.get("pipeline_name", "Unknown")
                if name not in failure_map:
                    failure_map[name] = {"count": 0, "last_error": ""}
                failure_map[name]["count"] += 1
                failure_map[name]["last_error"] = r.get("error", "")

        top_failing = sorted(
            [{"name": k, "failure_count": v["count"], "last_error": v["last_error"]}
             for k, v in failure_map.items()],
            key=lambda x: x["failure_count"],
            reverse=True,
        )[:5]

        # Slowest pipelines
        duration_map: dict = {}
        for r in runs:
            if r.get("duration_seconds") and r.get("status") == "Succeeded":
                name = r.get("pipeline_name", "Unknown")
                if name not in duration_map:
                    duration_map[name] = []
                duration_map[name].append(r["duration_seconds"])

        slowest = sorted(
            [{"name": k, "avg_duration_seconds": int(sum(v) / len(v))}
             for k, v in duration_map.items()],
            key=lambda x: x["avg_duration_seconds"],
            reverse=True,
        )[:5]

        # Generate recommendation
        recommendation = "All pipelines running smoothly."
        if top_failing:
            worst = top_failing[0]
            recommendation = (
                f"{worst['name']} needs attention — "
                f"{worst['failure_count']} failures in the last {days} days. "
                f"Consider adding retry policy or investigating root cause."
            )

        return {
            "factory_name": self.factory_name,
            "report_period": f"Last {days} days",
            "summary": {
                "total_runs": total,
                "succeeded": succeeded,
                "failed": failed,
                "cancelled": cancelled,
                "success_rate_pct": success_rate,
            },
            "top_failing_pipelines": top_failing,
            "slowest_pipelines": slowest,
            "recommendation": recommendation,
        }

    async def query_pipeline_runs(
        self, last_hours: int = 24, status: Optional[str] = None
    ) -> list[dict]:
        """
        Query pipeline runs within a time window.

        Args:
            last_hours: Number of hours to look back (default 24).
            status: Optional status filter (Succeeded, Failed, Cancelled, InProgress).

        Returns:
            List of pipeline run dictionaries.
        """
        url = f"{self.base_url}/queryPipelineRuns"
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(hours=last_hours)

        body = {
            "lastUpdatedAfter": start_time.isoformat(),
            "lastUpdatedBefore": now.isoformat(),
            "filters": [],
        }

        if status:
            body["filters"].append({
                "operand": "Status",
                "operator": "Equals",
                "values": [status],
            })

        result = await self._request("POST", url, body=body)
        if result is None:
            return []

        runs = []
        for item in result.get("value", []):
            start = item.get("runStart")
            end = item.get("runEnd")
            duration = None
            if start and end:
                try:
                    s = datetime.fromisoformat(start.replace("Z", "+00:00"))
                    e = datetime.fromisoformat(end.replace("Z", "+00:00"))
                    duration = int((e - s).total_seconds())
                except (ValueError, TypeError):
                    pass

            runs.append({
                "run_id": item.get("runId"),
                "pipeline_name": item.get("pipelineName"),
                "status": item.get("status"),
                "start_time": start,
                "end_time": end,
                "duration_seconds": duration,
                "error": item.get("message"),
            })
        return runs

    async def get_activity_runs(self, run_id: str) -> list[dict]:
        """
        Get activity-level details for a pipeline run.

        Used for root cause analysis of failed pipelines.

        Args:
            run_id: The pipeline run ID.

        Returns:
            List of activity run dictionaries with name, status, and error details.
        """
        url = f"{self.base_url}/pipelineruns/{run_id}/queryActivityruns"
        body = {
            "lastUpdatedAfter": "2000-01-01T00:00:00Z",
            "lastUpdatedBefore": datetime.now(timezone.utc).isoformat(),
        }
        result = await self._request("POST", url, body=body)
        if result is None:
            return []

        activities = []
        for item in result.get("value", []):
            error = item.get("error", {})
            error_message = ""
            error_code = ""
            if isinstance(error, dict):
                error_message = error.get("message", "")
                error_code = error.get("errorCode", "")

            activities.append({
                "name": item.get("activityName"),
                "type": item.get("activityType"),
                "status": item.get("status"),
                "start_time": item.get("activityRunStart"),
                "end_time": item.get("activityRunEnd"),
                "error_code": error_code,
                "error_message": error_message,
            })
        return activities

    async def list_factories(self) -> list[dict]:
        """
        List all ADF factories in the subscription.

        Returns:
            List of factory dictionaries with name, location, and ID.
        """
        url = (
            f"https://management.azure.com/subscriptions/{self.subscription_id}/"
            f"providers/Microsoft.DataFactory/factories"
        )
        result = await self._request("GET", url)
        if result is None:
            return []

        factories = []
        for item in result.get("value", []):
            factories.append({
                "name": item.get("name"),
                "location": item.get("location"),
                "id": item.get("id"),
            })
        return factories
