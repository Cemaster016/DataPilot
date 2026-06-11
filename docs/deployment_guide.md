# DataPilot Deployment Guide

## Production Deployment Checklist

This guide covers deploying DataPilot to a production Azure environment.

---

## Infrastructure Requirements

| Resource | SKU / Tier | Purpose |
|----------|-----------|---------|
| Azure Functions | Flex Consumption / Premium EP1 | Backend API hosting |
| Azure Data Factory | V2 | Pipeline orchestration target |
| Azure Key Vault | Standard | Secret management |
| Azure Storage Account | Standard GRS | Function storage + staging |
| Azure AD App Registration | — | Service principal for ADF access |
| Application Insights | — | Monitoring and diagnostics |

---

## 1. Azure AD Configuration

### Create App Registration

```bash
az ad app create --display-name "DataPilot-ServicePrincipal"
az ad sp create --id <app-id>
```

### Assign Roles

```bash
# Data Factory Contributor on the ADF instance
az role assignment create \
  --assignee <service-principal-id> \
  --role "Data Factory Contributor" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.DataFactory/factories/<factory>

# Storage Blob Data Reader on source storage accounts
az role assignment create \
  --assignee <service-principal-id> \
  --role "Storage Blob Data Reader" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.Storage/storageAccounts/<account>

# Key Vault Secrets User
az role assignment create \
  --assignee <service-principal-id> \
  --role "Key Vault Secrets User" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/<vault>
```

---

## 2. Key Vault Setup

Store connection strings as secrets with naming convention:

```
sql-connection-{linked-service-name}
```

Example:
```bash
az keyvault secret set \
  --vault-name your-keyvault \
  --name "sql-connection-synapse-analytics" \
  --value "Server=tcp:your-server.database.windows.net,1433;Database=your-db;..."
```

---

## 3. Function App Deployment

### Using Azure CLI

```bash
func azure functionapp publish your-function-app-name \
  --python \
  --build remote
```

### Using Docker

```bash
docker build -t datapilot:latest .
docker tag datapilot:latest your-acr.azurecr.io/datapilot:latest
docker push your-acr.azurecr.io/datapilot:latest

az functionapp config container set \
  --name your-function-app-name \
  --resource-group your-resource-group \
  --image your-acr.azurecr.io/datapilot:latest
```

### Using GitHub Actions (CI/CD)

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy DataPilot

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - uses: Azure/functions-action@v1
        with:
          app-name: your-function-app-name
          package: .
          publish-profile: ${{ secrets.AZURE_FUNCTIONAPP_PUBLISH_PROFILE }}
```

---

## 4. Monitoring Setup

### Application Insights

Ensure Application Insights is connected:

```bash
az functionapp config appsettings set \
  --name your-function-app-name \
  --resource-group your-resource-group \
  --settings APPINSIGHTS_INSTRUMENTATIONKEY=your-instrumentation-key
```

### Alerts

Configure alerts for:
- Function execution failures (> 5 in 5 minutes)
- Response time (> 30 seconds average)
- HTTP 5xx rate (> 1%)

---

## 5. Scaling Configuration

For Flex Consumption plan:
- **Always Ready Instances**: 1 (reduces cold start)
- **Maximum Instance Count**: 10
- **Instance Memory**: 2048 MB

For Premium plan:
- **Minimum instances**: 1
- **Maximum burst**: 10
- **Plan size**: EP1

---

## 6. Network Security

### Recommended Configuration

1. **VNet Integration**: Place Function App in VNet for private access to SQL/Storage
2. **Private Endpoints**: Use private endpoints for Key Vault, Storage, and SQL
3. **CORS**: Restrict to Power Platform domains only
4. **IP Restrictions**: Whitelist Power Platform outbound IPs if possible

```bash
az functionapp cors add \
  --name your-function-app-name \
  --resource-group your-resource-group \
  --allowed-origins "https://make.powerapps.com" "https://flow.microsoft.com"
```

---

## 7. Backup and Recovery

- **Code**: Stored in GitHub repository
- **Configuration**: Stored in Azure App Configuration or Key Vault
- **Secrets**: Managed via Key Vault with soft delete enabled
- **Deployment slots**: Use staging slot for zero-downtime deployments

---

## 8. Cost Estimation

| Resource | Estimated Monthly Cost |
|----------|----------------------|
| Azure Functions (Flex Consumption) | $5-20 (based on usage) |
| Application Insights | $5-15 |
| Key Vault | $1-5 |
| Total | ~$11-40/month |

*Costs vary based on invocation volume and data processed.*
