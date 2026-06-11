"""
Tests for ADFClient.

Covers client initialization, URL construction, and request handling.
Uses mocking for HTTP calls since we cannot hit real Azure APIs in tests.
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
import os

from shared.adf_client import ADFClient


class TestADFClientInit:
    """Test client initialization."""

    def test_init_with_params(self):
        """Client accepts explicit parameters."""
        client = ADFClient(
            subscription_id="test-sub",
            resource_group="test-rg",
            factory_name="test-factory",
        )
        assert client.subscription_id == "test-sub"
        assert client.resource_group == "test-rg"
        assert client.factory_name == "test-factory"

    def test_init_from_env_vars(self):
        """Client falls back to environment variables."""
        with patch.dict(os.environ, {
            "AZURE_SUBSCRIPTION_ID": "env-sub",
            "ADF_RESOURCE_GROUP": "env-rg",
            "ADF_FACTORY_NAME": "env-factory",
        }):
            client = ADFClient()
            assert client.subscription_id == "env-sub"
            assert client.resource_group == "env-rg"
            assert client.factory_name == "env-factory"

    def test_base_url_construction(self):
        """Base URL is constructed correctly."""
        client = ADFClient(
            subscription_id="my-sub",
            resource_group="my-rg",
            factory_name="my-factory",
        )
        expected = (
            "https://management.azure.com/subscriptions/my-sub/"
            "resourceGroups/my-rg/providers/Microsoft.DataFactory/"
            "factories/my-factory"
        )
        assert client.base_url == expected


class TestADFClientListPipelines:
    """Test list_pipelines method."""

    @pytest.mark.asyncio
    async def test_list_pipelines_success(self):
        """list_pipelines returns formatted pipeline list."""
        mock_response = {
            "value": [
                {
                    "name": "Pipeline1",
                    "id": "/pipelines/Pipeline1",
                    "properties": {
                        "description": "Test pipeline",
                        "activities": [{"name": "Copy1"}, {"name": "Copy2"}],
                    },
                },
                {
                    "name": "Pipeline2",
                    "id": "/pipelines/Pipeline2",
                    "properties": {
                        "description": "",
                        "activities": [],
                    },
                },
            ]
        }

        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response
            result = await client.list_pipelines()

        assert len(result) == 2
        assert result[0]["name"] == "Pipeline1"
        assert result[0]["activities_count"] == 2
        assert result[1]["name"] == "Pipeline2"
        assert result[1]["activities_count"] == 0

    @pytest.mark.asyncio
    async def test_list_pipelines_empty(self):
        """list_pipelines returns empty list when no pipelines exist."""
        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = {"value": []}
            result = await client.list_pipelines()

        assert result == []

    @pytest.mark.asyncio
    async def test_list_pipelines_not_found(self):
        """list_pipelines returns empty list on 404."""
        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = None
            result = await client.list_pipelines()

        assert result == []


class TestADFClientGetPipelineRun:
    """Test get_pipeline_run method."""

    @pytest.mark.asyncio
    async def test_get_pipeline_run_success(self):
        """get_pipeline_run returns formatted run details."""
        mock_response = {
            "runId": "run-123",
            "pipelineName": "TestPipeline",
            "status": "Succeeded",
            "runStart": "2024-01-15T10:00:00Z",
            "runEnd": "2024-01-15T10:05:00Z",
            "message": None,
            "parameters": {"param1": "value1"},
        }

        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response
            result = await client.get_pipeline_run("run-123")

        assert result["run_id"] == "run-123"
        assert result["pipeline_name"] == "TestPipeline"
        assert result["status"] == "Succeeded"
        assert result["duration_seconds"] == 300

    @pytest.mark.asyncio
    async def test_get_pipeline_run_not_found(self):
        """get_pipeline_run returns None for non-existent run."""
        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = None
            result = await client.get_pipeline_run("non-existent")

        assert result is None


class TestADFClientTriggerPipeline:
    """Test trigger_pipeline method."""

    @pytest.mark.asyncio
    async def test_trigger_pipeline_success(self):
        """trigger_pipeline returns run ID."""
        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = {"runId": "new-run-456"}
            result = await client.trigger_pipeline("MyPipeline", {"key": "value"})

        assert result["run_id"] == "new-run-456"
        mock_req.assert_called_once()

    @pytest.mark.asyncio
    async def test_trigger_pipeline_not_found(self):
        """trigger_pipeline returns None if pipeline doesn't exist."""
        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = None
            result = await client.trigger_pipeline("NonExistent")

        assert result is None


class TestADFClientListLinkedServices:
    """Test list_linked_services method."""

    @pytest.mark.asyncio
    async def test_sanitizes_secrets(self):
        """list_linked_services strips secret fields."""
        mock_response = {
            "value": [
                {
                    "name": "BlobService",
                    "properties": {
                        "type": "AzureBlobStorage",
                        "description": "Main blob",
                        "typeProperties": {
                            "serviceEndpoint": "https://storage.blob.core.windows.net",
                            "accountKey": "SECRET_KEY_HERE",
                        },
                    },
                }
            ]
        }

        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="factory",
        )

        with patch.object(client, "_request", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response
            result = await client.list_linked_services()

        assert len(result) == 1
        assert result[0]["name"] == "BlobService"
        # accountKey should be stripped
        conn_info = result[0]["connection_info"]
        assert "accountKey" not in conn_info
        assert "serviceEndpoint" in conn_info


class TestADFClientFactoryHealth:
    """Test get_factory_health method."""

    @pytest.mark.asyncio
    async def test_health_report_structure(self):
        """Health report has correct structure."""
        mock_runs = [
            {"run_id": "1", "pipeline_name": "P1", "status": "Succeeded", "duration_seconds": 120, "error": None},
            {"run_id": "2", "pipeline_name": "P1", "status": "Succeeded", "duration_seconds": 130, "error": None},
            {"run_id": "3", "pipeline_name": "P2", "status": "Failed", "duration_seconds": 60, "error": "Connection failed"},
            {"run_id": "4", "pipeline_name": "P1", "status": "Cancelled", "duration_seconds": None, "error": None},
        ]

        client = ADFClient(
            subscription_id="sub",
            resource_group="rg",
            factory_name="test-factory",
        )

        with patch.object(client, "query_pipeline_runs", new_callable=AsyncMock) as mock_query:
            mock_query.return_value = mock_runs
            result = await client.get_factory_health(days=7)

        assert result["factory_name"] == "test-factory"
        assert result["report_period"] == "Last 7 days"
        assert result["summary"]["total_runs"] == 4
        assert result["summary"]["succeeded"] == 2
        assert result["summary"]["failed"] == 1
        assert result["summary"]["cancelled"] == 1
        assert result["summary"]["success_rate_pct"] == 50.0
        assert len(result["top_failing_pipelines"]) == 1
        assert result["top_failing_pipelines"][0]["name"] == "P2"
