"""
Tests for ADFTemplateBuilder.

Covers dataset creation, pipeline creation, staging detection,
and file format inference.
"""

import pytest
from shared.template_builder import ADFTemplateBuilder


class TestBuildBlobDataset:
    """Test Blob Storage dataset payload creation."""

    def test_csv_dataset(self):
        """CSV blob dataset has correct structure."""
        payload = ADFTemplateBuilder.build_blob_dataset(
            name="TestDataset",
            linked_service="BlobLinkedService",
            container="raw-data",
            folder_path="2024/01",
            file_name="data.csv",
            file_format="csv",
        )
        props = payload["properties"]
        assert props["type"] == "DelimitedText"
        assert props["linkedServiceName"]["referenceName"] == "BlobLinkedService"
        assert props["linkedServiceName"]["type"] == "LinkedServiceReference"

        location = props["typeProperties"]["location"]
        assert location["type"] == "AzureBlobStorageLocation"
        assert location["container"] == "raw-data"
        assert location["folderPath"] == "2024/01"
        assert location["fileName"] == "data.csv"
        assert props["typeProperties"]["firstRowAsHeader"] is True

    def test_parquet_dataset(self):
        """Parquet blob dataset uses correct type."""
        payload = ADFTemplateBuilder.build_blob_dataset(
            name="ParquetDS",
            linked_service="BlobLS",
            container="analytics",
            folder_path="output",
            file_format="parquet",
        )
        assert payload["properties"]["type"] == "Parquet"

    def test_json_dataset(self):
        """JSON blob dataset uses correct type."""
        payload = ADFTemplateBuilder.build_blob_dataset(
            name="JsonDS",
            linked_service="BlobLS",
            container="landing",
            folder_path="events",
            file_name="events.json",
            file_format="json",
        )
        assert payload["properties"]["type"] == "Json"

    def test_no_filename_wildcard(self):
        """Omitting file_name creates a wildcard dataset."""
        payload = ADFTemplateBuilder.build_blob_dataset(
            name="WildcardDS",
            linked_service="BlobLS",
            container="data",
            folder_path="incoming",
            file_format="csv",
        )
        location = payload["properties"]["typeProperties"]["location"]
        assert "fileName" not in location


class TestBuildAdlsDataset:
    """Test ADLS Gen2 dataset payload creation."""

    def test_adls_csv_dataset(self):
        """ADLS CSV dataset has correct structure."""
        payload = ADFTemplateBuilder.build_adls_dataset(
            name="AdlsDataset",
            linked_service="AdlsLinkedService",
            filesystem="raw-zone",
            folder_path="2024/01/15",
            file_name="transactions.csv",
            file_format="csv",
        )
        props = payload["properties"]
        assert props["type"] == "DelimitedText"
        location = props["typeProperties"]["location"]
        assert location["type"] == "AzureBlobFSLocation"
        assert location["fileSystem"] == "raw-zone"
        assert location["folderPath"] == "2024/01/15"
        assert location["fileName"] == "transactions.csv"

    def test_adls_parquet_dataset(self):
        """ADLS Parquet dataset uses correct type."""
        payload = ADFTemplateBuilder.build_adls_dataset(
            name="ParquetDS",
            linked_service="AdlsLS",
            filesystem="curated",
            folder_path="facts",
            file_format="parquet",
        )
        assert payload["properties"]["type"] == "Parquet"


class TestBuildSqlDataset:
    """Test SQL dataset payload creation."""

    def test_sql_dataset(self):
        """SQL dataset has correct structure."""
        payload = ADFTemplateBuilder.build_sql_dataset(
            name="SqlDataset",
            linked_service="SynapseLinkedService",
            schema_name="dbo",
            table_name="FactTransactions",
        )
        props = payload["properties"]
        assert props["type"] == "AzureSqlTable"
        assert props["linkedServiceName"]["referenceName"] == "SynapseLinkedService"
        assert props["typeProperties"]["schema"] == "dbo"
        assert props["typeProperties"]["table"] == "FactTransactions"


class TestBuildCopyPipeline:
    """Test copy pipeline payload creation."""

    def test_basic_pipeline(self):
        """Basic pipeline structure is correct."""
        payload = ADFTemplateBuilder.build_copy_pipeline(
            name="CopyTest",
            source_dataset="SourceDS",
            sink_dataset="SinkDS",
            source_type="blob",
            sink_type="blob",
        )
        props = payload["properties"]
        assert len(props["activities"]) == 1
        activity = props["activities"][0]
        assert activity["type"] == "Copy"
        assert activity["name"] == "Copy_CopyTest"
        assert activity["inputs"][0]["referenceName"] == "SourceDS"
        assert activity["outputs"][0]["referenceName"] == "SinkDS"
        assert activity["typeProperties"]["source"]["type"] == "BlobSource"
        assert activity["typeProperties"]["sink"]["type"] == "BlobSink"

    def test_pipeline_with_column_mappings(self):
        """Pipeline includes column mappings when provided."""
        mappings = [
            {"source": {"name": "id"}, "sink": {"name": "ID"}},
            {"source": {"name": "name"}, "sink": {"name": "Name"}},
        ]
        payload = ADFTemplateBuilder.build_copy_pipeline(
            name="MappedCopy",
            source_dataset="Source",
            sink_dataset="Sink",
            source_type="blob",
            sink_type="sql",
            column_mappings=mappings,
        )
        activity = payload["properties"]["activities"][0]
        translator = activity["typeProperties"]["translator"]
        assert translator["type"] == "TabularTranslator"
        assert len(translator["mappings"]) == 2

    def test_pipeline_with_staging(self):
        """Pipeline includes staging when configured."""
        staging = {"linked_service": "StagingBlob", "container": "staging"}
        payload = ADFTemplateBuilder.build_copy_pipeline(
            name="StagedCopy",
            source_dataset="Source",
            sink_dataset="Sink",
            source_type="blob",
            sink_type="sql",
            staging_settings=staging,
        )
        activity = payload["properties"]["activities"][0]
        assert activity["typeProperties"]["enableStaging"] is True
        assert activity["typeProperties"]["stagingSettings"]["linkedServiceName"]["referenceName"] == "StagingBlob"

    def test_sql_sink_settings(self):
        """SQL sink includes write behavior settings."""
        payload = ADFTemplateBuilder.build_copy_pipeline(
            name="ToSql",
            source_dataset="Source",
            sink_dataset="Sink",
            source_type="blob",
            sink_type="sql",
        )
        activity = payload["properties"]["activities"][0]
        sink = activity["typeProperties"]["sink"]
        assert sink["type"] == "AzureSqlSink"
        assert sink["writeBehavior"] == "insert"


class TestDetectStagingRequired:
    """Test staging requirement detection."""

    def test_sql_sink_requires_staging(self):
        """SQL sinks always require staging."""
        assert ADFTemplateBuilder.detect_staging_required("blob", "sql") is True
        assert ADFTemplateBuilder.detect_staging_required("adls", "sql") is True
        assert ADFTemplateBuilder.detect_staging_required("sql", "sql") is True

    def test_blob_sink_no_staging(self):
        """Blob sinks never require staging."""
        assert ADFTemplateBuilder.detect_staging_required("sql", "blob") is False
        assert ADFTemplateBuilder.detect_staging_required("blob", "blob") is False

    def test_adls_sink_no_staging(self):
        """ADLS sinks never require staging."""
        assert ADFTemplateBuilder.detect_staging_required("blob", "adls") is False
        assert ADFTemplateBuilder.detect_staging_required("sql", "adls") is False


class TestInferFileFormat:
    """Test file format inference from extensions."""

    def test_csv_detection(self):
        """CSV files detected correctly."""
        assert ADFTemplateBuilder.infer_file_format("data.csv") == "csv"
        assert ADFTemplateBuilder.infer_file_format("path/to/file.csv") == "csv"
        assert ADFTemplateBuilder.infer_file_format("DATA.CSV") == "csv"

    def test_parquet_detection(self):
        """Parquet files detected correctly."""
        assert ADFTemplateBuilder.infer_file_format("data.parquet") == "parquet"

    def test_json_detection(self):
        """JSON files detected correctly."""
        assert ADFTemplateBuilder.infer_file_format("events.json") == "json"

    def test_avro_detection(self):
        """Avro files detected correctly."""
        assert ADFTemplateBuilder.infer_file_format("data.avro") == "avro"

    def test_excel_detection(self):
        """Excel files detected correctly."""
        assert ADFTemplateBuilder.infer_file_format("report.xlsx") == "excel"
        assert ADFTemplateBuilder.infer_file_format("old_report.xls") == "excel"

    def test_unknown_defaults_to_csv(self):
        """Unknown extensions default to csv."""
        assert ADFTemplateBuilder.infer_file_format("data.txt") == "csv"
        assert ADFTemplateBuilder.infer_file_format("unknown") == "csv"

    def test_tsv_maps_to_csv(self):
        """TSV files map to csv format."""
        assert ADFTemplateBuilder.infer_file_format("data.tsv") == "csv"
