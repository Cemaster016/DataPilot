# DataPilot Connector Setup Guide

## Complete Step-by-Step Guide for Deploying DataPilot

This guide covers the full deployment from Azure Functions to a working Copilot Studio agent in Microsoft Teams.

---

## Prerequisites

- Azure subscription with:
  - Azure Data Factory instance
  - Azure Functions (Flex Consumption or Premium plan)
  - Azure Key Vault
  - Storage Account (Blob + ADLS Gen2)
- Microsoft 365 with Copilot Studio licence
- Power Platform environment with custom connector capability
- Local development tools:
  - Python 3.11+
  - Azure Functions Core Tools v4
  - Azure CLI

---

## Step 1: Deploy Azure Functions to Azure

### 1.1 Clone and Configure

```bash
git clone https://github.com/Cemaster016/datapilot.git
cd datapilot
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 1.2 Configure Local Settings

```bash
cp .env.example local.settings.json
```

Edit `local.settings.json` to match this structure:

```json
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "AZURE_TENANT_ID": "your-tenant-id",
    "AZURE_CLIENT_ID": "your-client-id",
    "AZURE_CLIENT_SECRET": "your-client-secret",
    "AZURE_SUBSCRIPTION_ID": "your-subscription-id",
    "ADF_RESOURCE_GROUP": "your-resource-group",
    "ADF_FACTORY_NAME": "your-factory-name",
    "KEY_VAULT_URL": "https://your-keyvault.vault.azure.net/",
    "ENVIRONMENT": "development"
  }
}
```

### 1.3 Test Locally

```bash
func start
```

Test with curl:
```bash
curl http://localhost:7071/api/adf/factories
curl http://localhost:7071/api/adf/pipelines
```

### 1.4 Deploy to Azure

```bash
# Create the Function App (if not exists)
az functionapp create \
  --resource-group your-resource-group \
  --consumption-plan-location uksouth \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name your-function-app-name \
  --storage-account your-storage-account

# Deploy
func azure functionapp publish your-function-app-name
```

### 1.5 Configure Application Settings

```bash
az functionapp config appsettings set \
  --name your-function-app-name \
  --resource-group your-resource-group \
  --settings \
    AZURE_TENANT_ID=your-tenant-id \
    AZURE_CLIENT_ID=your-client-id \
    AZURE_SUBSCRIPTION_ID=your-subscription-id \
    ADF_RESOURCE_GROUP=your-resource-group \
    ADF_FACTORY_NAME=your-factory-name \
    KEY_VAULT_URL=https://your-keyvault.vault.azure.net/ \
    ENVIRONMENT=production
```

> **Note**: For production, use Managed Identity instead of client secrets. Enable system-assigned identity on the Function App and grant it Data Factory Contributor role on the ADF instance.

---

## Step 2: Create the Custom Power Platform Connector

### 2.1 Navigate to Power Platform

1. Go to [make.powerapps.com](https://make.powerapps.com)
2. Select your environment
3. Navigate to **Data** > **Custom Connectors**
4. Click **+ New custom connector** > **Import an OpenAPI file**

### 2.2 Import the OpenAPI Spec

1. Name: `DataPilot ADF Connector`
2. Upload file: `connector/openapi_spec.json`
3. Click **Import** then **Continue**

### 2.3 Configure General Settings

- **Scheme**: HTTPS
- **Host**: `your-function-app.azurewebsites.net`
- **Base URL**: `/api`

---

## Step 3: Configure API Key Authentication

1. **Authentication type**: API Key
2. **Parameter label**: `API Key`
3. **Parameter name**: `x-functions-key`
4. **Parameter location**: Header

Get your Function key:
```bash
az functionapp keys list \
  --name your-function-app-name \
  --resource-group your-resource-group
```

Use the `default` host key for the connector.

---

## Step 4: Create the Copilot Studio Agent

1. Go to [copilotstudio.microsoft.com](https://copilotstudio.microsoft.com)
2. Select your environment
3. Click **Create** > **New agent**
4. Name: `DataPilot`
5. Description: "Enterprise data engineering assistant for Azure Data Factory"
6. Language: English
7. Channel: Microsoft Teams

---

## Step 5: Connect the Agent to the Power Platform Connector

### Add All 16 Actions

1. In your agent, go to **Actions**
2. Click **+ Add action**
3. Search for "DataPilot ADF Connector"
4. Add ALL 16 actions:
   - listFactories
   - listPipelines
   - getPipelineStatus
   - triggerPipeline
   - cancelPipeline
   - listLinkedServices
   - listDatasets
   - getSchemaBlob
   - getSchemaAdls
   - getSchemaSql
   - createDatasetBlob
   - createDatasetAdls
   - createDatasetSql
   - createPipeline
   - getFactoryHealth
   - diagnosePipelineFailure

---

## Step 6: Paste the System Prompt

1. In your agent, go to **Settings** > **Generative AI**
2. Enable **Generative orchestration**
3. In the **Instructions** field, paste the ENTIRE content from `copilot_studio/system_prompt.md`
4. Save changes

---

## Step 7: Test the Full End-to-End Flow in Teams

### Publish to Teams

1. In Copilot Studio, click **Publish**
2. Go to **Channels** > **Microsoft Teams**
3. Click **Turn on Teams**
4. Open Teams and search for "DataPilot"

### Test Scenarios

| Test | Input | Expected Output |
|------|-------|-----------------|
| List pipelines | "Show me all pipelines" | List with names and activity counts |
| Pipeline status | "What's the status of run xyz?" | Status with emoji and duration |
| Create pipeline | "Copy transactions.csv to SQL" | Full creation flow |
| Health report | "Give me a 7-day health summary" | Formatted health report |
| Diagnose | "The nightly load failed" | RCA with suggested fixes |

---

## Step 8: Troubleshooting Common Issues

### Connection Errors

| Issue | Solution |
|-------|----------|
| "Unauthorized" from connector | Verify API key; regenerate if needed |
| "Connection refused" | Check Function App is running; verify URL |
| "Timeout" | Increase timeout in host.json |
| "CORS error" | Add Power Platform domain to CORS settings |

### Copilot Studio Issues

| Issue | Solution |
|-------|----------|
| Agent doesn't call actions | Set orchestration to "Generative" |
| Wrong action called | Review system prompt bucket rules |
| Agent asks too many questions | Add inference rules to prompt |

### ADF API Issues

| Issue | Solution |
|-------|----------|
| "ResourceNotFound" | Verify factory name in app settings |
| "AuthorizationFailed" | Grant Data Factory Contributor role |
| "RateLimited" | Client auto-retries; increase backoff |

---

## Security Checklist

- [ ] No secrets in source code
- [ ] Function App uses Managed Identity in production
- [ ] API key rotated regularly
- [ ] Key Vault access restricted
- [ ] HTTPS only
- [ ] Parameterized SQL queries (no concatenation)
- [ ] Linked service responses strip secrets
