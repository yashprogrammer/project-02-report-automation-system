// The container app and its alerts. Deploy after bootstrap.bicep and after the
// first image is in the registry.

param location string = resourceGroup().location

@description('Image tag already pushed to the registry (the Git commit SHA).')
param imageTag string

var name = 'research-workbench'
var suffix = uniqueString(resourceGroup().id)

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: '${name}-env'
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: 'rwbacr${suffix}'
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: 'rwbkv${suffix}'
}

resource appIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: '${name}-app'
}

var url = 'https://${name}.${environment.properties.defaultDomain}'

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: name
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${appIdentity.id}': {} }
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        { server: registry.properties.loginServer, identity: appIdentity.id }
      ]
      secrets: [
        for secret in ['groq-api-key', 'tavily-api-key', 'jwt-secret']: {
          name: secret
          keyVaultUrl: '${vault.properties.vaultUri}secrets/${secret}'
          identity: appIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'app'
          image: '${registry.properties.loginServer}/${name}:${imageTag}'
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'LLM_PROVIDER', value: 'groq' }
            { name: 'COOKIE_SECURE', value: 'true' }
            // TLS ends at the Container Apps ingress, so the app cannot infer its address.
            { name: 'PUBLIC_URL', value: url }
            // Trust X-Forwarded-For only from the platform's internal ingress network.
            { name: 'FORWARDED_ALLOW_IPS', value: '100.64.0.0/10' }
            { name: 'GROQ_API_KEY', secretRef: 'groq-api-key' }
            { name: 'TAVILY_API_KEY', secretRef: 'tavily-api-key' }
            { name: 'JWT_SECRET', secretRef: 'jwt-secret' }
          ]
          volumeMounts: [
            { volumeName: 'data', mountPath: '/app/data' }
          ]
          probes: [
            {
              type: 'Startup'
              httpGet: { path: '/health', port: 8000 }
              periodSeconds: 5
              failureThreshold: 30
            }
            {
              type: 'Liveness'
              httpGet: { path: '/health', port: 8000 }
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: { path: '/ready', port: 8000 }
              periodSeconds: 10
            }
          ]
        }
      ]
      // SQLite and the in-process worker allow exactly one copy of the app.
      scale: { minReplicas: 1, maxReplicas: 1 }
      volumes: [
        {
          name: 'data'
          storageType: 'AzureFile'
          storageName: 'appdata'
          // nobrl: SMB byte-range locks make SQLite report "database is locked".
          mountOptions: 'nobrl,mfsymlinks,cache=strict'
        }
      ]
    }
  }
}

resource serverErrors 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: '${name}-5xx'
  location: 'global'
  properties: {
    description: 'More than 5 server errors in 5 minutes.'
    severity: 2
    enabled: true
    scopes: [app.id]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          criterionType: 'StaticThresholdCriterion'
          name: 'errors'
          metricName: 'Requests'
          dimensions: [{ name: 'statusCodeCategory', operator: 'Include', values: ['5xx'] }]
          operator: 'GreaterThan'
          threshold: 5
          timeAggregation: 'Total'
        }
      ]
    }
  }
}

resource appDown 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: '${name}-no-replica'
  location: 'global'
  properties: {
    description: 'No running copy of the app.'
    severity: 1
    enabled: true
    scopes: [app.id]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          criterionType: 'StaticThresholdCriterion'
          name: 'replicas'
          metricName: 'Replicas'
          operator: 'LessThan'
          threshold: 1
          timeAggregation: 'Maximum'
        }
      ]
    }
  }
}

output url string = url
