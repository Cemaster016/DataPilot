"""
ADF JSON Payload Template Builder.

Constructs ADF-compliant JSON payloads for datasets and pipelines.
Supports Azure Blob Storage, ADLS Gen2, and Azure SQL / Synapse
as both source and sink in copy pipelines.

Features:
- Dataset creation for Blob, ADLS Gen2, and SQL
- Copy pipeline creation with proper source/sink type handling
- Automatic staging detection for SQL sink scenarios
- File format inference from file extensions
- Column mapping integration

All methods are static and produce validated ADF JSON structures
ready to be submitted via the ADF REST API.
"""

import os
from typing import Optional


class ADFTemplateBuilder:
    """
    Static builder for ADF-compliant JSON payloads.

    Produces dataset and pipeline definitions that conform to the
    Azure Data Factory REST API schema (API version 2018-06-01).

    Example usage:
        >>> payload = ADFTemplateBuilder.build_blob_dataset(
        ...     name="MyDataset",
        ...     linked_service="BlobLinkedService",
        ...     container="raw-data",
        ...     folder_path="2024/01",
        ...     file_name="transactions.csv",
        ...     file_format="csv"
        ... )
    """

    # Format type mappings for ADF dataset types
    FORMAT_TYPE_MAP = {
        "csv": "DelimitedText",
        "json": "Json",
        "parquet": "Parquet",
        "avro": "Avro",
        "excel": "Excel",
    }

    @staticmethod
    def build_blob_dataset(
        name: str,
        linked_service: str,
        container: str,
        folder_path: str,
        file_name: Optional[str] = None,
        file_format: str = "csv",
    ) -> dict:
        """
        Build an ADF-compliant dataset JSON for Azure Blob Storage.

        Args:
            name: Dataset name.
            linked_service: Name of the Blob Storage linked service.
            container: Blob container name.
            folder_path: Folder path within the container.
            file_name: Optional file name (omit for wildcard).
            file_format: File format - csv, json, parquet, avro, or excel.

        Returns:
            ADF dataset JSON payload ready for PUT /datasets/{name}.

        Example output:
            {
                "properties": {
                    "type": "DelimitedText",
                    "linkedServiceName": {
                        "referenceName": "BlobLinkedService",
                        "type": "LinkedServiceReference"
                    },
                    "typeProperties": {
                        "location": {
                            "type": "AzureBlobStorageLocation",
                            "container": "raw-data",
                            "folderPath": "2024/01",
                            "fileName": "data.csv"
                        },
                        ...
                    }
                }
            }
        """
        dataset_type = ADFTemplateBuilder.FORMAT_TYPE_MAP.get(
            file_format.lower(), "DelimitedText"
        )

        location = {
            "type": "AzureBlobStorageLocation",
            "container": container,
            "folderPath": folder_path,
        }
        if file_name:
            location["fileName"] = file_name

        type_properties = {"location": location}

        # Add format-specific properties
        if file_format.lower() == "csv":
            type_properties["columnDelimiter"] = ","
            type_properties["rowDelimiter"] = "\n"
            type_properties["encodingName"] = "UTF-8"
            type_properties["firstRowAsHeader"] = True
            type_properties["quoteChar"] = '"'
        elif file_format.lower() == "json":
            type_properties["encodingName"] = "UTF-8"

        payload = {
            "properties": {
                "type": dataset_type,
                "linkedServiceName": {
                    "referenceName": linked_service,
                    "type": "LinkedServiceReference",
                },
                "typeProperties": type_properties,
                "schema": [],
            }
        }

        return payload

    @staticmethod
    def build_adls_dataset(
        name: str,
        linked_service: str,
        filesystem: str,
        folder_path: str,
        file_name: Optional[str] = None,
        file_format: str = "csv",
    ) -> dict:
        """
        Build an ADF-compliant dataset JSON for Azure Data Lake Storage Gen2.

        Args:
            name: Dataset name.
            linked_service: Name of the ADLS Gen2 linked service.
            filesystem: ADLS filesystem (container) name.
            folder_path: Folder path within the filesystem.
            file_name: Optional file name (omit for wildcard).
            file_format: File format - csv, json, parquet, avro, or excel.

        Returns:
            ADF dataset JSON payload ready for PUT /datasets/{name}.
        """
        dataset_type = ADFTemplateBuilder.FORMAT_TYPE_MAP.get(
            file_format.lower(), "DelimitedText"
        )

        location = {
            "type": "AzureBlobFSLocation",
            "fileSystem": filesystem,
            "folderPath": folder_path,
        }
        if file_name:
            location["fileName"] = file_name

        type_properties = {"location": location}

        if file_format.lower() == "csv":
            type_properties["columnDelimiter"] = ","
            type_properties["rowDelimiter"] = "\n"
            type_properties["encodingName"] = "UTF-8"
            type_properties["firstRowAsHeader"] = True
            type_properties["quoteChar"] = '"'
        elif file_format.lower() == "json":
            type_properties["encodingName"] = "UTF-8"

        payload = {
            "properties": {
                "type": dataset_type,
                "linkedServiceName": {
                    "referenceName": linked_service,
                    "type": "LinkedServiceReference",
                },
                "typeProperties": type_properties,
                "schema": [],
            }
        }

        return payload

    @staticmethod
    def build_sql_dataset(
        name: str,
        linked_service: str,
        schema_name: str,
        table_name: str,
    ) -> dict:
        """
        Build an ADF-compliant dataset JSON for Azure SQL or Synapse.

        Args:
            name: Dataset name.
            linked_service: Name of the SQL/Synapse linked service.
            schema_name: Database schema name (e.g., 'dbo').
            table_name: Table name.

        Returns:
            ADF dataset JSON payload ready for PUT /datasets/{name}.

        Example output:
            {
                "properties": {
                    "type": "AzureSqlTable",
                    "linkedServiceName": {...},
                    "typeProperties": {
                        "schema": "dbo",
                        "table": "FactTransactions"
                    }
                }
            }
        """
        payload = {
            "properties": {
                "type": "AzureSqlTable",
                "linkedServiceName": {
                    "referenceName": linked_service,
                    "type": "LinkedServiceReference",
                },
                "typeProperties": {
                    "schema": schema_name,
                    "table": table_name,
                },
                "schema": [],
            }
        }

        return payload

    @staticmethod
    def build_copy_pipeline(
        name: str,
        source_dataset: str,
        sink_dataset: str,
        source_type: str,
        sink_type: str,
        column_mappings: Optional[list] = None,
        staging_settings: Optional[dict] = None,
        description: str = "",
    ) -> dict:
        """
        Build an ADF-compliant pipeline JSON with a CopyActivity.

        Handles all source/sink type combinations including staging
        configuration for SQL sinks that require PolyBase or COPY command.

        Args:
            name: Pipeline name.
            source_dataset: Name of the source dataset.
            sink_dataset: Name of the sink dataset.
            source_type: Source type - blob, adls, or sql.
            sink_type: Sink type - blob, adls, or sql.
            column_mappings: Optional list of column mapping dicts in ADF format.
            staging_settings: Optional staging configuration for SQL sinks.
            description: Optional pipeline description.

        Returns:
            ADF pipeline JSON payload ready for PUT /pipelines/{name}.

        Source/Sink type mappings:
            blob -> BlobSource / BlobSink
            adls -> AzureBlobFSSource / AzureBlobFSSink
            sql  -> AzureSqlSource / AzureSqlSink
        """
        source_type_map = {
            "blob": "BlobSource",
            "adls": "AzureBlobFSSource",
            "sql": "AzureSqlSource",
            "sqlserver": "SqlServerSource",
        }

        sink_type_map = {
            "blob": "BlobSink",
            "adls": "AzureBlobFSSink",
            "sql": "AzureSqlSink",
            "sqlserver": "SqlServerSink",
        }

        source_config = {"type": source_type_map.get(source_type, "BlobSource")}
        sink_config = {"type": sink_type_map.get(sink_type, "BlobSink")}

        # Add SQL-specific settings
        if sink_type in ("sql", "sqlserver"):
            sink_config["writeBehavior"] = "insert"
            sink_config["sqlWriterUseTableLock"] = False

        copy_activity = {
            "name": f"Copy_{name}",
            "type": "Copy",
            "inputs": [
                {
                    "referenceName": source_dataset,
                    "type": "DatasetReference",
                }
            ],
            "outputs": [
                {
                    "referenceName": sink_dataset,
                    "type": "DatasetReference",
                }
            ],
            "typeProperties": {
                "source": source_config,
                "sink": sink_config,
                "enableStaging": staging_settings is not None,
            },
        }

        # Add column mappings if provided
        if column_mappings:
            copy_activity["typeProperties"]["translator"] = {
                "type": "TabularTranslator",
                "mappings": column_mappings,
            }

        # Add staging settings for SQL sinks
        if staging_settings:
            copy_activity["typeProperties"]["enableStaging"] = True
            copy_activity["typeProperties"]["stagingSettings"] = {
                "linkedServiceName": {
                    "referenceName": staging_settings.get("linked_service"),
                    "type": "LinkedServiceReference",
                },
                "path": staging_settings.get("container", "staging"),
            }

        pipeline_payload = {
            "properties": {
                "description": description or f"Copy pipeline: {name}",
                "activities": [copy_activity],
                "annotations": [],
            }
        }

        return pipeline_payload

    @staticmethod
    def detect_staging_required(source_type: str, sink_type: str) -> bool:
        """
        Determine if staging via Blob Storage is required for the copy operation.

        Staging is required when:
        - Sink is Azure SQL or Synapse (uses PolyBase or COPY command)
        - Source is on-premises SQL Server going to Synapse

        Args:
            source_type: Source type identifier (blob, adls, sql, sqlserver).
            sink_type: Sink type identifier (blob, adls, sql, sqlserver).

        Returns:
            True if staging is required, False otherwise.
        """
        sql_sinks = {"sql", "sqlserver", "synapse"}
        if sink_type.lower() in sql_sinks:
            return True
        return False

    @staticmethod
    def infer_file_format(file_name_or_path: str) -> str:
        """
        Detect file format from file extension.

        Args:
            file_name_or_path: File name or path with extension.

        Returns:
            Format string: csv, json, parquet, avro, or excel.
            Defaults to csv if extension is unrecognized.

        Examples:
            >>> ADFTemplateBuilder.infer_file_format("data.csv")
            'csv'
            >>> ADFTemplateBuilder.infer_file_format("path/to/file.parquet")
            'parquet'
            >>> ADFTemplateBuilder.infer_file_format("report.xlsx")
            'excel'
        """
        extension_map = {
            ".csv": "csv",
            ".tsv": "csv",
            ".json": "json",
            ".parquet": "parquet",
            ".avro": "avro",
            ".xlsx": "excel",
            ".xls": "excel",
        }

        file_lower = file_name_or_path.lower()
        for ext, fmt in extension_map.items():
            if file_lower.endswith(ext):
                return fmt

        return "csv"
