# Azure deployment

GitHub Actions (OIDC) builds the image, pushes it to Azure Container Registry and updates a
Container App. Secrets live in Key Vault, data on an Azure Files share, logs in Log Analytics.

## First deployment

1. Resource group:

       az group create -n rg-research-workbench -l eastus2

2. Registry, vault, storage, environment and identities (keys are read from your shell):

       az deployment group create -g rg-research-workbench -f infra/azure/bootstrap.bicep \
         -p githubSubjectPrefix=<from: gh api repos/OWNER/REPO/actions/oidc/customization/sub> \
         -p groqApiKey="$GROQ_API_KEY" tavilyApiKey="$TAVILY_API_KEY" jwtSecret="$(openssl rand -hex 32)"

3. In GitHub, add secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` and
   variables `AZURE_RESOURCE_GROUP`, `AZURE_CONTAINER_APP` (`research-workbench`),
   `AZURE_ACR_NAME`. Push to `deploy/azure` to build the first image.

4. Create the app, then set the `AZURE_APP_URL` variable to the printed URL:

       az deployment group create -g rg-research-workbench -f infra/azure/app.bicep \
         -p imageTag=<commit sha>

Re-running step 2 writes a new `jwtSecret`, which signs everyone out.

## Removing it

`infra/azure/destroy.sh` deletes the resource group, including all accounts and reports.
