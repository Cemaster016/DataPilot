# DataPilot — Autonomous Data Engineering Agent for Azure Data Factory

> Create ADF pipelines, monitor runs, and diagnose failures
> through natural language in Microsoft Teams — no Portal navigation required.

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue)
![Azure Functions v4](https://img.shields.io/badge/Azure%20Functions-v4-blue)
![Copilot Studio](https://img.shields.io/badge/Copilot%20Studio-Enabled-green)
![Power Platform](https://img.shields.io/badge/Power%20Platform-Connector-purple)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow)

---

## Overview

DataPilot is an enterprise-grade autonomous conversational agent that democratises Azure Data Factory operations for data engineering teams.

Engineers and analysts type natural language requests into Microsoft Teams. DataPilot handles the full data movement lifecycle: discovering linked services and datasets, fetching schemas from source and sink, intelligently mapping columns, building ADF-compliant JSON payloads, creating the pipeline, and triggering execution — all from a single conversation.

**Built for a Tier-1 Nigerian commercial bank. Production-deployed.**

### The Problem It Solves

Creating a single ADF copy pipeline the traditional way requires:

1. Navigate to Azure Portal → Data Factory → Author
2. Create source linked service (if not exists)
3. Create source dataset with schema
4. Create sink linked service (if not exists)
5. Create sink dataset with schema
6. Create pipeline with Copy activity
7. Configure source/sink settings
8. Configure column mappings
9. Configure staging (if SQL sink)
10. Publish and trigger

**This takes 20-45 minutes for an experienced engineer.**

With DataPilot, the same operation is:

```
Engineer: "Copy the transactions CSV from the raw-data container
           to the analytics SQL table in Synapse"

DataPilot: ✅ Found linked services: raw-storage, synapse-analytics
           ✅ Schema fetched: 18 columns from source
           ✅ Schema fetched: 18 columns from sink
           ✅ 16 columns auto-mapped, 2 need review
           ✅ Staging configured via blob-staging container
           ✅ Pipeline 'Copy_transactions_to_analytics' created

           Shall I trigger it now?
```

**Under 2 minutes. No Portal navigation.**

---

## Architecture

DataPilot uses a three-layer hybrid architecture:

```
┌──────────────────────────────────────────────────────────────────┐
│                    MICROSOFT TEAMS (User Interface)               │
│                 Engineer types natural language request           │
└──────────────────────────┬───────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│              MICROSOFT COPILOT STUDIO (Frontend / AI Layer)       │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                  GENERATIVE ORCHESTRATION                │    │
│  │                                                          │    │
│  │  System Prompt (AI Instructions):                        │    │
│  │  • SOURCE/SINK parameter bucket separation               │    │
│  │  • Storage type detection (blob/adls/sql)                │    │
│  │  • File format inference from context                    │    │
│  │  • Staging requirement detection                         │    │
│  │  • Conversation flow management                          │    │
│  │  • Error translation to plain English                    │    │
│  └──────────────────────────┬───────────────────────────────┘   │
└─────────────────────────────┼────────────────────────────────────┘
                              │  Tool calls via Power Platform
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│         POWER PLATFORM CUSTOM CONNECTOR (Middleware Layer)        │
│                                                                   │
│  OpenAPI 2.0 / Swagger spec mapping 16 operations                │
│  API Key authentication to Azure Functions                        │
│  Typed request/response schemas                                   │
└──────────────────────────────┬───────────────────────────────────┘
                               │  HTTPS + API Key
                               ▼
┌──────────────────────────────────────────────────────────────────┐
│              AZURE FUNCTIONS (Backend — 16 Endpoints)            │
│                    Python 3.11 · Flex Consumption                │
│                                                                   │
│  DISCOVERY          SCHEMA           DATASET CREATION            │
│  fn_list_factories  fn_get_schema_   fn_create_dataset_blob      │
│  fn_list_pipelines    _blob          fn_create_dataset_adls      │
│  fn_list_linked_    fn_get_schema_   fn_create_dataset_sql       │
│    services           _adls                                       │
│  fn_list_datasets   fn_get_schema_   PIPELINE OPERATIONS         │
│                       _sql           fn_create_pipeline           │
│  MONITORING                          fn_trigger_pipeline          │
│  fn_factory_health                   fn_cancel_pipeline           │
│  fn_get_pipeline_                    fn_get_pipeline_status       │
│    status                                                         │
│  fn_diagnose_failure                                              │
│                                                                   │
│  ┌────────────────────────────────────────────────────────┐      │
│  │              SHARED MODULES                             │      │
│  │  adf_client.py     — ADF REST API + asyncio.gather     │      │
│  │  template_builder.py — ADF JSON payload construction   │      │
│  │  schema_mapper.py  — Three-tier fuzzy column mapping   │      │
│  │  auth.py           — Azure credential management       │      │
│  └────────────────────────────────────────────────────────┘      │
└──────────────────────────────┬───────────────────────────────────┘
                               │
              ┌────────────────┼─────────────────┐
              ▼                ▼                  ▼
    ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
    │ Azure Data   │  │ Azure Blob   │  │  Azure SQL /     │
    │ Factory      │  │ Storage /    │  │  Synapse         │
    │              │  │ ADLS Gen2    │  │  Analytics       │
    │ Pipelines    │  │              │  │                  │
    │ Datasets     │  │ Source files │  │ Sink tables      │
    │ Linked Svcs  │  │ Staging      │  │                  │
    └──────────────┘  └──────────────┘  └──────────────────┘
```

---

## The 16 Azure Function Endpoints

| # | Function | Route | Method | Purpose |
|---|----------|-------|--------|---------|
| 1 | fn_list_factories | /adf/factories | GET | List ADF factories in subscription |
| 2 | fn_list_pipelines | /adf/pipelines | GET | List all pipelines in factory |
| 3 | fn_get_pipeline_status | /adf/pipelines/status | POST | Get run status + activity details |
| 4 | fn_trigger_pipeline | /adf/pipelines/trigger | POST | Trigger a pipeline run |
| 5 | fn_cancel_pipeline | /adf/pipelines/cancel | POST | Cancel a running pipeline |
| 6 | fn_list_linked_services | /adf/linked-services | GET | List linked services |
| 7 | fn_list_datasets | /adf/datasets | GET | List all datasets |
| 8 | fn_get_schema_blob | /adf/schema/blob | POST | Fetch schema from Blob Storage |
| 9 | fn_get_schema_adls | /adf/schema/adls | POST | Fetch schema from ADLS Gen2 |
| 10 | fn_get_schema_sql | /adf/schema/sql | POST | Fetch schema from SQL/Synapse |
| 11 | fn_create_dataset_blob | /adf/datasets/blob | POST | Create Blob dataset in ADF |
| 12 | fn_create_dataset_adls | /adf/datasets/adls | POST | Create ADLS dataset in ADF |
| 13 | fn_create_dataset_sql | /adf/datasets/sql | POST | Create SQL dataset in ADF |
| 14 | fn_create_pipeline | /adf/pipelines/create | POST | Create complete copy pipeline |
| 15 | fn_factory_health | /adf/factory/health | POST | Factory-wide health report |
| 16 | fn_diagnose_failure | /adf/pipelines/diagnose | POST | RCA for failed pipeline runs |

---

## Key Design Decisions

### 1. Storage-Type-Specific Dataset Endpoints

Instead of one generic dataset creation endpoint, DataPilot uses three separate endpoints (blob, adls, sql). This decision was deliberate:

Each storage type has fundamentally different parameters — container vs filesystem vs schema_name, different ADF dataset types (DelimitedText vs AzureBlobFSFile vs AzureSqlTable), different authentication patterns, and different schema discovery methods. A generic endpoint forces the caller (and the LLM) to handle all variations in a single payload, leading to ambiguity and parameter errors. Three focused endpoints each have flat, precisely-typed parameters with no optional/conditional logic.

### 2. SOURCE/SINK Parameter Bucket Separation

The Copilot Studio system prompt enforces strict separation between source and sink context. When the LLM fills tool parameters, it draws from two distinct buckets:

```
SOURCE bucket: linked service, container/filesystem/schema,
               path/table, format, credentials context

SINK bucket:   linked service, container/filesystem/schema,
               path/table, format, staging config
```

This prevents the most common LLM error in data movement tasks: accidentally using source credentials or paths for the sink, or vice versa.

### 3. Async Parallel Execution

Schema fetching for source and sink happens in parallel:

```python
source_schema, sink_schema = await asyncio.gather(
    get_schema(source_config),
    get_schema(sink_config)
)
```

For factory health reports, multiple time windows are fetched in parallel. This reduces total response time by 40-60% compared to sequential calls.

### 4. Three-Tier Fuzzy Schema Mapper

Column mapping uses three confidence levels:

```
CONFIRMED  (≥95 score): Auto-mapped, included silently
SUGGESTED  (75-94 score): Mapped but flagged for engineer review
UNRESOLVED (<75 score): Reported back, requires manual mapping
```

This gives engineers confidence in auto-mapped columns while flagging ambiguous matches for review.

---

## Supported Data Movement Paths

| Source | Sink | Staging | Notes |
|--------|------|---------|-------|
| Blob Storage | Blob Storage | No | Direct binary copy |
| Blob Storage | ADLS Gen2 | No | Auto format detection |
| Blob Storage | Azure SQL | Yes (Blob) | COPY command routing |
| Blob Storage | Synapse | Yes (Blob) | PolyBase or COPY |
| ADLS Gen2 | ADLS Gen2 | No | Same-lake moves |
| ADLS Gen2 | Azure SQL | Yes (Blob) | Staging required |
| ADLS Gen2 | Synapse | Yes (Blob) | PolyBase or COPY |
| Azure SQL | Blob Storage | No | Export to flat file |
| Azure SQL | ADLS Gen2 | No | Export to data lake |
| Azure SQL | Synapse | Yes (Blob) | Cross-SQL via staging |
| Synapse | Blob Storage | No | Export to flat file |

---

## Setup and Deployment

### Prerequisites

- Azure subscription with Data Factory instance
- Microsoft 365 with Copilot Studio licence
- Power Platform environment with custom connector capability
- Python 3.11, Azure Functions Core Tools v4

### 1. Deploy Azure Functions

```bash
git clone https://github.com/Cemaster016/datapilot.git
cd datapilot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example local.settings.json
# Fill in local.settings.json
func start
# Deploy to Azure:
func azure functionapp publish your-function-app-name
```

### 2. Create Power Platform Connector

```
Power Platform Admin Center
→ Custom Connectors → New custom connector
→ Import OpenAPI file → connector/openapi_spec.json
→ Set host to your-function-app.azurewebsites.net
→ Configure API key authentication
→ Test each action
→ Save and publish
```

### 3. Create Copilot Studio Agent

```
copilotstudio.microsoft.com
→ Create → New agent → DataPilot
→ Instructions → Paste content from copilot_studio/system_prompt.md
→ Actions → Add action → Select your custom connector
→ Add all 16 actions
→ Test in Teams
```

See `docs/connector_setup.md` for detailed step-by-step guide.

---

## Example Conversations

### Creating a Pipeline

```
Engineer: Copy the daily-transactions.csv from the
          raw-data blob container to the FactTransactions
          table in our Synapse analytics warehouse

DataPilot: I'll set that up for you.

          Checking linked services... ✅
          Fetching source schema (CSV, 24 columns)... ✅
          Fetching sink schema (SQL table, 24 columns)... ✅

          Column mapping results:
          ✅ 22 columns auto-mapped
          ⚠ 2 columns need review:
            • txn_ref_no → TransactionReference (82% match)
            • value_dt → ValueDate (79% match)

          Staging: Using blob-staging container via
                   AzureBlobStorageLinkedService ✅

          Pipeline 'Copy_DailyTxns_to_FactTransactions' created.

          Shall I trigger it now?

Engineer: Yes, go ahead

DataPilot: ✅ Pipeline triggered. Run ID: abc123def
           I'll let you know when it completes.
```

### Diagnosing a Failure

```
Engineer: The nightly data load failed again, can you check?

DataPilot: Checking the latest failed run...

           ❌ Pipeline: Load_CustomerData_Nightly
           Failed at: 02:34 AM (after 8 min 12 sec)
           Failed activity: CopyFromSQL

           Root cause:
           UserErrorConnectionFailed on source linked service.
           The SQL Server connection timed out.

           Recommended actions:
           1. Check if the source SQL Server is accessible
              from the ADF integration runtime
           2. Verify firewall rules allow ADF outbound IP range
           3. Check if maintenance window was active at 02:34 AM

           Shall I trigger a retry now?
```

### Factory Health Report

```
Engineer: Give me a health summary for the last 7 days

DataPilot: 📊 Factory Health Report — Last 7 Days

           Total runs:     142
           ✅ Succeeded:   138  (97.2%)
           ❌ Failed:        3   (2.1%)
           ⏹ Cancelled:     1   (0.7%)

           Top failing pipeline:
           • Load_ExternalFeed_Daily (2 failures)
             Last error: File not found — check source availability

           Slowest pipeline:
           • Full_Warehouse_Refresh (avg 47 min)

           Recommendation:
           Load_ExternalFeed_Daily needs attention —
           consider adding retry policy or source validation.
```

---

## Impact

| Metric | Before | After |
|--------|--------|-------|
| Pipeline creation time | 20-45 minutes | Under 2 minutes |
| Portal navigation required | Yes — 10+ screens | Zero |
| Technical skill required | Senior data engineer | Any team member |
| Failure diagnosis time | 15-30 minutes (Azure Monitor) | Under 1 minute (Teams) |
| Parallel schema fetching | N/A | 40-60% faster via asyncio.gather |

---

## Running Tests

```bash
pip install pytest pytest-mock pytest-asyncio
pytest tests/ -v
```

---

## Project Structure

```
datapilot/
├── host.json                    # Azure Functions host configuration
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container deployment
├── .env.example                 # Environment variable template
├── .gitignore                   # Git ignore rules
├── README.md                    # This file
│
├── shared/                      # Shared modules
│   ├── __init__.py
│   ├── adf_client.py           # ADF REST API client (async)
│   ├── auth.py                 # Azure credential helper
│   ├── template_builder.py     # ADF JSON payload builder
│   └── schema_mapper.py        # Fuzzy three-tier column mapper
│
├── functions/                   # 16 Azure Function endpoints
│   ├── fn_list_factories/
│   ├── fn_list_pipelines/
│   ├── fn_get_pipeline_status/
│   ├── fn_trigger_pipeline/
│   ├── fn_cancel_pipeline/
│   ├── fn_list_linked_services/
│   ├── fn_list_datasets/
│   ├── fn_get_schema_blob/
│   ├── fn_get_schema_adls/
│   ├── fn_get_schema_sql/
│   ├── fn_create_dataset_blob/
│   ├── fn_create_dataset_adls/
│   ├── fn_create_dataset_sql/
│   ├── fn_create_pipeline/
│   ├── fn_factory_health/
│   └── fn_diagnose_failure/
│
├── connector/
│   └── openapi_spec.json        # Power Platform connector spec
│
├── copilot_studio/
│   └── system_prompt.md         # Copilot Studio AI instructions
│
├── docs/
│   ├── lucidchart_architecture.md
│   ├── deployment_guide.md
│   └── connector_setup.md
│
└── tests/
    ├── __init__.py
    ├── test_schema_mapper.py
    ├── test_template_builder.py
    └── test_adf_client.py
```

---

## License

MIT License — see LICENSE file.

---

## Author

**Olaolu Adeniyi**
Senior AI / ML Engineer · API & Agentic Systems · Banking & FinTech

- Portfolio: [adeniyi-olaolu-portfolio.onrender.com](https://adeniyi-olaolu-portfolio.onrender.com/)
- GitHub: [github.com/Cemaster016](https://github.com/Cemaster016)
- LinkedIn: [linkedin.com/in/adeniyi-olaolu-peter](https://linkedin.com/in/adeniyi-olaolu-peter)
