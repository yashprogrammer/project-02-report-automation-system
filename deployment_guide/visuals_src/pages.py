"""Text of the five visualizers. Names are those of the project's Bicep deployment."""

WF = ".github/workflows/deploy-azure.yml"
BOOT = "infra/azure/bootstrap.bicep"
APP = "infra/azure/app.bicep"


def step(frm, to, packet, say, term, code=None):
    return {"from": frm, "to": to, "packet": packet, "say": say, "term": term, "code": code}


def text(name, *lines):
    return {"file": name, "first": 0, "lines": list(lines), "marks": []}


OIDC = {
    "slug": "oidc", "short": "OIDC", "title": "GitHub OIDC → Azure",
    "subtitle": "Prove who you are, get short-lived access, store no password.",
    "bad": {"head": "❌ Traditional way: client secret (we avoided this)", "items": [
        ["👤", "Create a service principal"], ["🔑", "Generate a long-lived secret"], ["🐙", "Store it in GitHub"], ["☁️", "GitHub logs in with it"]],
        "verdict": "If the secret leaks, it works until someone rotates it."},
    "good": {"head": "✅ What we built: federated credential", "items": [
        ["🐙", "GitHub signs a token for this run"], ["📨", "The run sends it to Azure"], ["🔎", "Azure checks issuer and subject"], ["🎫", "Azure returns short-lived access"]],
        "verdict": "No Azure password exists to steal."},
    "actors": [["⚙️", "GitHub Actions", "deploy job"], ["🪪", "GitHub OIDC", "token issuer"], ["🛡️", "Microsoft Entra ID", "checks the token"],
               ["🤖", "Managed identity", "research-workbench-github"], ["☁️", "Azure", "ACR + Container App"]],
    "steps": [
        step(0, 0, "push to deploy/azure", "A push starts the deploy job. The job asks for permission to request an identity token.", "id-token: write",
             (WF, "  deploy:", 10, ["id-token: write"])),
        step(0, 1, "please sign a token", "The `azure/login` action asks GitHub's token service for a token about **this** run. It passes three IDs, not a password.", "OIDC token request",
             (WF, "uses: azure/login@v3", 5, ["client-id", "tenant-id", "subscription-id"])),
        step(1, 0, "signed JWT", "GitHub returns a signed token. Its **subject** says which repository and branch is running. It lives only a few minutes.", "JWT claims: iss, sub, aud",
             text("token claims (shortened)", '{ "iss": "https://token.actions.githubusercontent.com",', '  "sub": "repo:OWNER@ID/REPO@ID:ref:refs/heads/deploy/azure",', '  "aud": "api://AzureADTokenExchange" }')),
        step(0, 2, "JWT + client ID", "The job sends that token to Microsoft Entra ID and names the identity it wants to act as.", "Token exchange"),
        step(2, 3, "issuer? subject? audience?", "Entra ID compares the token with the trust rule stored on the identity. All three must match exactly.", "Federated credential",
             (BOOT, "resource githubTrust", 12, ["issuer:", "subject:", "audiences:"])),
        step(2, 0, "Azure access token", "It matches, so Entra ID gives the job a short-lived Azure token. A fork or another branch gets nothing.", "Workload identity federation"),
        step(0, 4, "push image, update app", "The token can only do what the identity's roles allow: push to the registry and update Container Apps in one resource group.", "Least privilege (RBAC)",
             (BOOT, "resource githubPushesImages", 18, ["acrPush", "scope: registry", "containerAppsContributor"])),
    ],
    "config": {"title": "What we configured in Azure", "rows": [
        ["Issuer", "`https://token.actions.githubusercontent.com`"], ["Subject", "`repo:OWNER@ID/REPO@ID:ref:refs/heads/deploy/azure` (one more for `main`)"],
        ["Audience", "`api://AzureADTokenExchange`"], ["GitHub “secrets”", "`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`"]],
        "note": "The three values are **identifiers**, like a user name. Without a token that matches the rule, they give no access."},
    "analogy": {"title": "master key or same-day wristband", "bad": ["Client secret = master key", ["Works until you change it", "Anyone who copies it gets in"]],
                "good": ["OIDC token = wristband", ["New one for every run", "Expires in minutes", "Names the repository and branch"]]},
    "lab": {"q": "who gets into Azure?", "options": [
        ["Push to deploy/azure", True, "Subject ends in `refs/heads/deploy/azure`. It matches, so the job signs in."],
        ["Push to a feature branch", False, "The subject names another branch. No credential matches, so sign-in fails (AADSTS700213)."],
        ["Someone's fork runs the same file", False, "The subject carries **their** owner and repository IDs. No match."],
        ["Attacker only knows your three IDs", False, "They have no token signed by GitHub for your repository."]]},
    "why": [["Nothing to rotate", "There is no stored Azure password."], ["Narrow", "Bound to one repository and the listed branches."],
            ["Limited", "Roles stop at the registry and one resource group."], ["Still protect the branch", "Whoever can push to `deploy/azure` can deploy. Guard that branch."]],
    "result": "GitHub deploys to Azure without any Azure password stored anywhere.",
}

ACR = {
    "slug": "acr-container-apps", "short": "ACR + Container Apps", "title": "From code to a running app",
    "subtitle": "Azure Container Registry keeps the image. Container Apps runs it.",
    "bad": {"head": "❌ Traditional way: a server you manage", "items": [
        ["🖥️", "Create a virtual machine"], ["📁", "Copy code onto it"], ["🔧", "Install Python and Node by hand"], ["🔁", "Restart and hope"]],
        "verdict": "Every server drifts. A bad release means downtime."},
    "good": {"head": "✅ What we built: image + revision", "items": [
        ["📦", "Build one image"], ["🗄️", "Push it to ACR"], ["🆕", "Create a revision"], ["🩺", "Send traffic when ready"]],
        "verdict": "Same image everywhere. The old version serves until the new one is ready."},
    "actors": [["⚙️", "GitHub Actions", "builds"], ["🗄️", "ACR", "stores images"], ["📦", "Container Apps", "runs revisions"], ["🩺", "Probes", "/health, /ready"], ["🧑", "User", "HTTPS"]],
    "steps": [
        step(0, 0, "docker build", "The Dockerfile builds the React screens first, then copies them into a Python image. One image holds the whole app.", "Multi-stage build",
             ("Dockerfile", "FROM node:22-slim", 18, ["AS web", "COPY --from=web", "CMD"])),
        step(0, 1, "image:commit-SHA", "The image is tagged with the commit SHA and pushed to the registry. You can always tell which code an image holds.", "Immutable tag",
             (WF, "name: Build and push image", 7, ["IMAGE=${{", "docker push"])),
        step(0, 2, "update --image", "The pipeline tells Container Apps to use the new image. That creates a new **revision**, a frozen version of the app.", "Revision",
             (WF, "REVISION=$(az containerapp update", 2, ["containerapp update"])),
        step(1, 2, "pull image", "The app downloads the image with its own identity, which has only AcrPull. The registry has no admin password.", "Managed identity pull",
             (APP, "registries: [", 3, ["identity: appIdentity.id"])),
        step(3, 2, "are you alive? ready?", "Azure calls the new copy. **Startup** gives it time to boot, **liveness** restarts it if it hangs, **readiness** decides if it may get users.", "Health probes",
             (APP, "probes: [", 18, ["type: 'Startup'", "type: 'Liveness'", "type: 'Readiness'"])),
        step(0, 2, "is it ready yet?", "The pipeline waits until the new revision is the ready one. If it never is, the job fails and the old revision keeps serving.", "Safe rollout",
             (WF, "for attempt in", 7, ["latestReadyRevisionName", "did not become ready"])),
        step(4, 2, "https request", "Ingress sends users to the ready revision on port 8000. We keep exactly one replica.", "Ingress and scale",
             (APP, "ingress: {", 6, ["external: true", "targetPort: 8000"])),
    ],
    "config": {"title": "What we configured", "rows": [["Registry", "Basic tier, admin user off"], ["Size", "0.5 vCPU, 1 GiB"], ["Replicas", "min 1, max 1"],
        ["Revision mode", "Single"], ["Ingress", "External, port 8000, HTTPS only"]],
        "note": "One replica because SQLite and the research worker live inside the app."},
    "analogy": {"title": "cooking on site or a sealed meal box", "bad": ["Server = cooking in every kitchen", ["Each kitchen differs", "Mistakes show up while serving"]],
                "good": ["Image = sealed meal box", ["Packed once, same everywhere", "The registry is the fridge", "A revision is today's box on the counter"]]},
    "lab": {"q": "what do users see?", "options": [
        ["New revision passes its probes", True, "Traffic moves to the new revision. The old one is retired."],
        ["New revision crashes at start", True, "Users stay on the old revision. The pipeline goes red. We saw this with a wrong storage key (`VolumeMountFailure`)."],
        ["Set max replicas to 3", False, "Three copies would write one SQLite database and each run its own worker. Do not do this."]]},
    "why": [["Repeatable", "The image that was tested is the image that runs."], ["Rollback", "Point the app at an older SHA."],
            ["No server care", "No operating system to patch yourself."], ["Limit", "One replica means one research job at a time."]],
    "result": "A push becomes a tagged image, then a revision, and users move to it only when it is ready.",
}

KV = {
    "slug": "key-vault", "short": "Key Vault", "title": "How Key Vault keeps the API keys",
    "subtitle": "One secret, one home. The app gets it by reference.",
    "bad": {"head": "❌ The keys should not live here", "items": [
        ["🐙", "Git repository"], ["📄", "Workflow or Bicep file"], ["🐳", "Docker image"], ["📝", "A committed .env file"]],
        "verdict": "Copied with every clone, and kept in history."},
    "good": {"head": "✅ What we built", "items": [
        ["🗝️", "Keys stored in the vault"], ["🤖", "App identity may read them"], ["🔗", "App holds only a link"], ["🌱", "Value appears as an env variable"]],
        "verdict": "The code and the image never contain a key."},
    "actors": [["🧑‍💻", "You", "set the keys once"], ["🗝️", "Key Vault", "rwbkv…"], ["🤖", "App identity", "Secrets User"], ["📦", "Container App", "references"], ["🐍", "FastAPI", "reads env"]],
    "steps": [
        step(0, 1, "groq, tavily, jwt", "At the first deployment your keys go in as **secure parameters** and are written into the vault.", "Secure parameter",
             (BOOT, "resource vault", 25, ["enableRbacAuthorization", "name: 'groq-api-key'", "name: 'jwt-secret'"])),
        step(2, 1, "may I read?", "Only an identity with a role can read. The app's identity gets **Key Vault Secrets User**, on this vault only.", "Azure RBAC",
             (BOOT, "resource appReadsSecrets", 9, ["scope: vault", "keyVaultSecretsUser"])),
        step(3, 1, "secret URL", "The container app stores a link to each secret, not its value, and says which identity to use.", "Key Vault reference",
             (APP, "secrets: [", 7, ["keyVaultUrl", "identity: appIdentity.id"])),
        step(1, 3, "value", "Azure fetches the value with the app identity. The link has no version, so the latest version is used.", "Versionless reference"),
        step(3, 4, "GROQ_API_KEY=…", "The value reaches the program as an environment variable. The code just reads it.", "secretRef",
             (APP, "{ name: 'GROQ_API_KEY'", 3, ["secretRef"])),
        step(0, 1, "new key version", "To rotate, save a new version in the vault. Azure picks it up within about 30 minutes and restarts the revision. No rebuild.", "Rotation"),
    ],
    "config": {"title": "What we configured", "rows": [["Secrets", "`groq-api-key`, `tavily-api-key`, `jwt-secret`"], ["Permission model", "Azure role-based access"],
        ["App role", "Key Vault Secrets User"], ["GitHub identity", "No role on the vault"], ["Soft delete", "7 days"]],
        "note": "Even the subscription Owner needs a data role before they can see secret values."},
    "analogy": {"title": "sticky note or bank locker", "bad": ["Key in code = note on the desk", ["Everyone who passes can copy it"]],
                "good": ["Vault = bank locker", ["You carry only the locker number", "The bank checks who you are", "Change the contents, the number stays"]]},
    "lab": {"q": "who can read the Groq key?", "options": [
        ["The running app", True, "It has Key Vault Secrets User through its identity."],
        ["Someone who clones the repo", False, "The repository holds only secret **names**."],
        ["The GitHub pipeline, asking the vault", False, "Its identity has no vault role. But it ships the code that receives the key, so protect the deploy branch."],
        ["Owner with no data role", False, "They see “not authorized” until they add a role to themselves (an Owner can do that)."]]},
    "why": [["One place to change", "Rotate in the vault, not in code."], ["Small access", "One role, one vault."],
            ["Not switched on", "We did not turn on vault audit logs, so reads are not recorded."], ["Careful", "Running bootstrap again writes a new `jwt-secret` and signs everyone out."]],
    "result": "The keys live only in Key Vault. Git, the image and the templates hold names, not values.",
}

FILES = {
    "slug": "azure-files", "short": "Azure Files", "title": "Where the data survives",
    "subtitle": "Containers are thrown away. The Azure Files share stays.",
    "bad": {"head": "❌ Data inside the container", "items": [
        ["📦", "App writes to its own disk"], ["🆕", "New release starts a new container"], ["🗑️", "Old disk is gone"]],
        "verdict": "Accounts, research and reports vanish on every release."},
    "good": {"head": "✅ What we built: a mounted share", "items": [
        ["🗄️", "Create a file share"], ["🔌", "Register it in the environment"], ["📂", "Mount it at /app/data"], ["💾", "SQLite and reports live there"]],
        "verdict": "Replace the container as often as you like. The files stay."},
    "actors": [["🐍", "App", "writes files"], ["📂", "/app/data", "mount point"], ["🌐", "SMB, port 445", "network"], ["🗄️", "Azure Files", "share appdata"], ["📦", "New container", "next release"]],
    "steps": [
        step(0, 1, "research.db, reports", "The image tells the app to keep everything under one folder, `/app/data`.", "DATA_DIR",
             ("Dockerfile", "ENV PYTHONUNBUFFERED", 1, ["DATA_DIR=/app/data"])),
        step(3, 3, "create share", "A storage account holds a file share called `appdata`, 5 GiB, stored with three copies in one datacentre.", "Standard LRS",
             (BOOT, "resource storage", 20, ["Standard_LRS", "name: 'appdata'", "shareQuota"])),
        step(2, 3, "account key", "The Container Apps environment is given the account name and key, once. Apps then refer to it by name.", "Environment storage",
             (BOOT, "resource environmentStorage", 12, ["accountKey", "accessMode"])),
        step(1, 2, "mount", "The share is mounted into the container. To the app it looks like a normal folder, but each file operation crosses the network using **SMB**, the file-sharing protocol, on **TCP port 445**.", "Volume mount",
             (APP, "volumes: [", 8, ["storageName: 'appdata'", "mountOptions"])),
        step(0, 3, "save (no byte locks)", "SQLite normally asks for byte-range locks, which misbehave on SMB. `nobrl` stops sending them. That is safe only because one copy of the app writes.", "nobrl + rollback journal",
             ("research_and_analyst/database/db_config.py", "# Use rollback journaling", 2, ["journal_mode=DELETE"])),
        step(0, 0, "only one copy", "So the app is pinned to one replica.", "Single writer", (APP, "// SQLite and the in-process worker", 2, ["maxReplicas: 1"])),
        step(4, 3, "same files", "On the next release a new container mounts the same share and finds the same database.", "State outlives compute"),
    ],
    "config": {"title": "What we configured", "rows": [["Share", "`appdata`, SMB, 5 GiB"], ["Mounted at", "`/app/data`"], ["Mount options", "`nobrl,mfsymlinks,cache=strict`"],
        ["Access", "Storage account key, Read/Write"], ["Backup", "None"]],
        "note": "Deleting the resource group deletes the share and all data."},
    "analogy": {"title": "hotel room or your own suitcase", "bad": ["Container disk = hotel room", ["Check out, and everything left there is cleared"]],
                "good": ["File share = suitcase", ["Moves to the next room", "Same things inside"]]},
    "lab": {"q": "is the data still there?", "options": [
        ["Deploy a new version", True, "The new container mounts the same share."],
        ["The container crashes and restarts", True, "The files are on the share, not in the container."],
        ["Wrong storage key in the environment", False, "The app cannot start: `VolumeMountFailure`, mount error(13): Permission denied. The data is safe but unreachable."],
        ["Delete the resource group", False, "The share goes with it. We keep no backup."]]},
    "why": [["Simple", "No database server to run."], ["Durable", "Survives releases and restarts."],
            ["Limit", "SQLite on a network share allows one writer. To scale out, move to a database server such as PostgreSQL."], ["Add for real use", "Turn on share backup."]],
    "result": "The container is disposable and the data is not, as long as the share exists.",
}

MON = {
    "slug": "monitoring", "short": "Monitor + Log Analytics", "title": "How we see what the app is doing",
    "subtitle": "Logs tell the story. Metrics count. Alerts raise a flag.",
    "bad": {"head": "❌ Without monitoring", "items": [["🙋", "A user says it is broken"], ["🤔", "You guess"], ["🔁", "Restart and lose the clues"]],
            "verdict": "You find out last, and cannot say why."},
    "good": {"head": "✅ What we built", "items": [["🖨️", "App prints logs"], ["📚", "Log Analytics keeps them"], ["📈", "Azure counts metrics"], ["🚩", "Alert rules watch the counts"]],
             "verdict": "Search what happened, and see when something crosses a line."},
    "actors": [["📦", "Container App", "logs and counts"], ["📚", "Log Analytics", "30 days"], ["📈", "Azure Monitor", "metrics"], ["🚩", "Alert rules", "two"], ["🧑‍💻", "You", "portal"]],
    "steps": [
        step(0, 0, "print", "The app writes log lines to its output. Azure also writes **system** lines, such as a container failing to start.", "Console and system logs"),
        step(0, 1, "log lines", "The environment is connected to a Log Analytics workspace, so every line is stored there.", "Log Analytics workspace",
             (BOOT, "resource logs", 20, ["retentionInDays", "destination: 'log-analytics'"])),
        step(4, 1, "KQL query", "You search the logs with a query. This one shows the newest application lines.", "KQL",
             text("Logs blade: application log", "ContainerAppConsoleLogs_CL", "| where ContainerAppName_s == 'research-workbench'", "| order by TimeGenerated desc", "| project TimeGenerated, RevisionName_s, Log_s", "| take 100")),
        step(4, 1, "why did it not start?", "For start-up and restart problems, ask the system log instead.", "System log",
             text("Logs blade: platform events", "ContainerAppSystemLogs_CL", "| where ContainerAppName_s == 'research-workbench'", "| order by TimeGenerated desc", "| project TimeGenerated, RevisionName_s, Reason_s, Log_s", "| take 50")),
        step(0, 2, "requests, replicas", "Separately, Azure counts things about the app: requests by status code, and running replicas.", "Metrics"),
        step(2, 3, "> 5 errors in 5 min", "Rule one: more than 5 server errors (5xx) within 5 minutes, checked every minute.", "Metric alert, severity 2",
             (APP, "resource serverErrors", 25, ["metricName: 'Requests'", "values: ['5xx']", "threshold: 5"])),
        step(2, 3, "replicas < 1", "Rule two: no running copy of the app.", "Metric alert, severity 1",
             (APP, "resource appDown", 24, ["metricName: 'Replicas'", "threshold: 1"])),
        step(3, 4, "fired (portal only)", "A fired alert changes state in the portal. We added no action group, so **no email or message is sent**.", "Action group (not set up)"),
    ],
    "config": {"title": "What we configured", "rows": [["Workspace", "`research-workbench-logs`, kept 30 days"], ["Alert", "`research-workbench-5xx`"], ["Alert", "`research-workbench-no-replica`"],
        ["Notifications", "None"]], "note": "Open the app in the portal, then Monitoring → Log stream, Logs, Metrics or Alerts."},
    "analogy": {"title": "diary, speedometer and smoke alarm", "bad": ["No records = no memory", ["You only know it is broken now"]],
                "good": ["Three tools", ["Logs are the diary: what happened", "Metrics are the speedometer: how much", "Alerts are the smoke alarm, here with the bell unplugged"]]},
    "lab": {"q": "does an alert fire?", "options": [
        ["The app has no running copy for a while", True, "The no-replica rule fires (severity 1), in the portal only."],
        ["Ten requests return 500 in a minute", True, "More than 5 server errors: the 5xx rule fires."],
        ["A research job fails in the background", False, "The web requests still succeed, so no rule fires. Only the log line “Research job failed” records it."],
        ["A user types a wrong password", False, "That is a 4xx answer, not a server error."]]},
    "why": [["Find causes", "`VolumeMountFailure` in the system log pointed at a wrong storage key."], ["Know early", "Alerts watch while you do not."],
            ["Gap", "Background job failures raise no alert. A log alert would cover that."], ["Cost", "Log storage and alert rules are billed, mostly small amounts."]],
    "result": "Logs explain, metrics count, alerts flag. Add an action group so that someone hears about it.",
}

CICD = {
    "slug": "cicd", "short": "CI/CD pipeline", "title": "CI/CD: from git push to live",
    "subtitle": "Every push is tested, packaged and released the same way.",
    "bad": {"head": "❌ Releasing by hand", "items": [
        ["💻", "Test on your laptop, maybe"], ["📦", "Build the image yourself"], ["⬆️", "Upload it by hand"], ["🖱️", "Click in the portal"]],
        "verdict": "Steps get skipped, and nobody knows what is running."},
    "good": {"head": "✅ What we built: GitHub Actions", "items": [
        ["🧪", "Test"], ["📦", "Build and push"], ["🚀", "Release a revision"], ["🩺", "Check it is ready"]],
        "verdict": "One push. A failed test stops the release."},
    "actors": [["🧑‍💻", "You", "git push"], ["🧪", "test job", "CI"], ["🚀", "deploy job", "CD"], ["🗄️", "ACR", "images"], ["📦", "Container Apps", "revisions"]],
    "steps": [
        step(0, 1, "push", "A push to `main` or `deploy/azure` starts the workflow. Changes to documents only are ignored.", "Trigger",
             (WF, "on:", 5, ["branches:", "paths-ignore"])),
        step(1, 1, "ruff, pytest, vitest", "**CI**: a clean machine installs the project, checks the code, runs the tests and builds the screens.", "Continuous integration",
             (WF, "  test:", 20, ["ruff check", "python -m pytest", "run test"])),
        step(1, 2, "tests passed", "The deploy job starts only if the test job succeeded.", "needs: test",
             (WF, "  deploy:", 3, ["needs: test"])),
        step(2, 2, "OIDC login", "The job signs in as the **first identity**, `research-workbench-github`, with no stored password.", "Deploy identity",
             (WF, "uses: azure/login@v3", 5, ["client-id"])),
        step(2, 3, "image:commit-SHA", "It builds the image, tags it with the commit SHA and pushes it. Its **AcrPush** role allows this.", "Build once",
             (WF, "name: Build and push image", 7, ["az acr login", "docker push"])),
        step(2, 4, "use this image", "It tells the container app to use the new image. Its **Container Apps Contributor** role allows this.", "Continuous deployment",
             (WF, "REVISION=$(az containerapp update", 2, ["containerapp update"])),
        step(3, 4, "pull image, read keys", "The new revision uses the **second identity**, `research-workbench-app`, to pull the image and read the keys from Key Vault.", "Runtime identity",
             (APP, "registries: [", 10, ["identity: appIdentity.id }", "keyVaultUrl"])),
        step(2, 4, "ready yet?", "The job waits for the new revision to be ready. If it never is, the job fails and the old revision keeps serving.", "Safe rollout",
             (WF, "for attempt in", 7, ["latestReadyRevisionName", "did not become ready"])),
        step(2, 4, "GET /ready", "Last, a smoke test calls the live address.", "Smoke test",
             (WF, "name: Smoke test the live URL", 3, ["/ready"])),
    ],
    "config": {"title": "Our two managed identities", "rows": [
        ["`research-workbench-github`", "Used by the pipeline. **AcrPush** on the registry, **Container Apps Contributor** on the resource group."],
        ["`research-workbench-app`", "Used by the running app. **AcrPull** on the registry, **Key Vault Secrets User** on the vault."]],
        "note": "Two jobs, two identities: the pipeline has no role on the vault, and the app cannot push images or change itself."},
    "analogy": {"title": "delivery person and shop assistant", "bad": ["One master account for both", ["A leak gives away everything"]],
                "good": ["Two identities", ["The delivery person (pipeline) can only drop boxes in the store room and put a new one on the shelf",
                                            "The shop assistant (app) can only take boxes out and open the key locker"]]},
    "lab": {"q": "does it reach users?", "options": [
        ["All tests pass and the app starts", True, "Released. Users move to the new revision."],
        ["One test fails", False, "The deploy job never runs. Nothing changes in Azure."],
        ["The new version cannot start", False, "The job goes red and users stay on the old revision."],
        ["You only edit a README", False, "`paths-ignore` skips the workflow."],
        ["You open a pull request", False, "The Azure workflow runs on pushes to the two branches, or when started by hand."]]},
    "why": [["Same steps every time", "Nothing depends on memory."], ["Traceable", "The image tag is the commit."],
            ["One at a time", "A second release waits for the first to finish."], ["Limit", "There is no approval step: a push to these branches goes live."]],
    "result": "A git push is tested, built, released and checked, by an identity that can do only that.",
}

PAGES = [OIDC, ACR, KV, FILES, MON, CICD]
