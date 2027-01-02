// Everything that must exist before the first image is built: registry, vault,
// storage, logs, the Container Apps environment and the two identities.
// Deploy once per resource group. See README.md in this folder.

@description('Azure region for every resource.')
param location string = resourceGroup().location

@description('Prefix of the OIDC subject GitHub sends for this repository.')
param githubSubjectPrefix string

@description('Branches whose workflow runs may deploy.')
param deployBranches array = ['main', 'deploy/azure']

@secure()
param groqApiKey string

@secure()
param tavilyApiKey string

@secure()
@minLength(32)
param jwtSecret string

var name = 'research-workbench'
var suffix = uniqueString(resourceGroup().id)
var acrPull = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var acrPush = '8311e382-0749-4cb8-b61a-304f252e45ec'
var keyVaultSecretsUser = '4633458b-17de-408a-b874-0445c86b69e6'
var containerAppsContributor = '358470bc-b998-42bd-ab17-a7e34c199c0f'

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${name}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${name}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

// SQLite databases, LangGraph checkpoints and report files.
resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'rwb${suffix}'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    supportsHttpsTrafficOnly: true
  }

  resource files 'fileServices' = {
    name: 'default'

    resource share 'shares' = {
      name: 'appdata'
      properties: { shareQuota: 5 }
    }
  }
}

resource environmentStorage 'Microsoft.App/managedEnvironments/storages@2024-03-01' = {
  parent: environment
  name: 'appdata'
  properties: {
    azureFile: {
      accountName: storage.name
      accountKey: storage.listKeys().keys[0].value
      shareName: 'appdata'
      accessMode: 'ReadWrite'
    }
  }
  dependsOn: [storage::files::share]
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'rwbacr${suffix}'
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'rwbkv${suffix}'
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    softDeleteRetentionInDays: 7
  }

  resource groq 'secrets' = {
    name: 'groq-api-key'
    properties: { value: groqApiKey }
  }

  resource tavily 'secrets' = {
    name: 'tavily-api-key'
    properties: { value: tavilyApiKey }
  }

  resource jwt 'secrets' = {
    name: 'jwt-secret'
    properties: { value: jwtSecret }
  }
}

// Identity the running app uses to pull its image and read its secrets.
resource appIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${name}-app'
  location: location
}

// Identity GitHub Actions signs in as. No password or key exists for it.
resource deployIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${name}-github'
  location: location
}

// Azure rejects parallel writes to federated credentials on one identity.
@batchSize(1)
resource githubTrust 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [
  for branch in deployBranches: {
    parent: deployIdentity
    name: 'github-${replace(branch, '/', '-')}'
    properties: {
      issuer: 'https://token.actions.githubusercontent.com'
      subject: '${githubSubjectPrefix}:ref:refs/heads/${branch}'
      audiences: ['api://AzureADTokenExchange']
    }
  }
]

resource appPullsImages 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, appIdentity.id, acrPull)
  scope: registry
  properties: {
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPull)
  }
}

resource appReadsSecrets 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(vault.id, appIdentity.id, keyVaultSecretsUser)
  scope: vault
  properties: {
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUser)
  }
}

resource githubPushesImages 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, deployIdentity.id, acrPush)
  scope: registry
  properties: {
    principalId: deployIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPush)
  }
}

// Resource-group scope: updating an app also needs to join its environment.
resource githubUpdatesApp 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, deployIdentity.id, containerAppsContributor)
  properties: {
    principalId: deployIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', containerAppsContributor)
  }
}

output registryName string = registry.name
output vaultName string = vault.name
output githubClientId string = deployIdentity.properties.clientId
