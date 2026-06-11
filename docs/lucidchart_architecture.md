# DataPilot Architecture Diagram

## Overview

This document contains the draw.io XML for the DataPilot architecture diagram.
Use [app.diagrams.net](https://app.diagrams.net) (free, no account needed) to render it.

## Instructions

1. Go to [app.diagrams.net](https://app.diagrams.net)
2. Click **File → New**
3. Click **Extras → Edit Diagram**
4. Paste the XML below
5. Click **OK**
6. Export: **File → Export as → PNG** (high resolution, 300 DPI)
7. Save as: `docs/architecture.png`
8. Also save the `.drawio` file as: `docs/architecture.drawio`

---

## Architecture Layers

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

## draw.io XML

Copy and paste this into **Extras → Edit Diagram** in draw.io:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<mxGraphModel dx="1422" dy="762" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1400" pageHeight="900" math="0" shadow="0">
  <root>
    <mxCell id="0"/>
    <mxCell id="1" parent="0"/>
    <mxCell id="2" value="Microsoft Teams" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;fontSize=14;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="400" y="20" width="600" height="60" as="geometry"/>
    </mxCell>
    <mxCell id="3" value="Microsoft Copilot Studio&#xa;Generative Orchestration" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontSize=14;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="300" y="120" width="800" height="100" as="geometry"/>
    </mxCell>
    <mxCell id="4" value="Power Platform Custom Connector&#xa;OpenAPI 2.0 · 16 Operations · API Key Auth" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=12;" vertex="1" parent="1">
      <mxGeometry x="350" y="260" width="700" height="60" as="geometry"/>
    </mxCell>
    <mxCell id="5" value="Azure Functions (Python 3.11 · Flex Consumption)&#xa;16 HTTP Endpoints + Shared Modules" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#e1d5e7;strokeColor=#9673a6;fontSize=14;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="200" y="360" width="1000" height="200" as="geometry"/>
    </mxCell>
    <mxCell id="6" value="Azure Data Factory" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontSize=12;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="250" y="620" width="250" height="80" as="geometry"/>
    </mxCell>
    <mxCell id="7" value="Azure Blob Storage&#xa;/ ADLS Gen2" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontSize=12;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="575" y="620" width="250" height="80" as="geometry"/>
    </mxCell>
    <mxCell id="8" value="Azure SQL /&#xa;Synapse Analytics" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontSize=12;fontStyle=1;" vertex="1" parent="1">
      <mxGeometry x="900" y="620" width="250" height="80" as="geometry"/>
    </mxCell>
    <mxCell id="9" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="2" target="3" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
    <mxCell id="10" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="3" target="4" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
    <mxCell id="11" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="4" target="5" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
    <mxCell id="12" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="5" target="6" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
    <mxCell id="13" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="5" target="7" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
    <mxCell id="14" style="edgeStyle=orthogonalEdgeStyle;" edge="1" source="5" target="8" parent="1">
      <mxGeometry relative="1" as="geometry"/>
    </mxCell>
  </root>
</mxGraphModel>
```

---

## Exporting

After pasting the XML in draw.io:
1. **File → Export as → PNG** (set scale to 2x or 300 DPI for high resolution)
2. Save as: `docs/architecture.png`
3. Also: **File → Save as** → `docs/architecture.drawio`
4. Commit the `.drawio` file so others can edit the diagram later
