# AWS deployment

The project's deployment diagram targets Azure. This is the same pipeline on AWS.

| Diagram (Azure) | Here (AWS) |
| --- | --- |
| GitHub Actions, OIDC login | GitHub Actions, OIDC role `research-workbench-github-deploy` |
| GitHub Secrets and Variables | `AWS_ROLE_ARN` secret; `AWS_REGION`, `ECR_REPOSITORY`, `ECS_CLUSTER`, `ECS_SERVICE`, `APP_URL` variables |
| Azure Container Registry | Amazon ECR |
| Azure Container Apps | Amazon ECS on Fargate (one ARM64 task) behind an internal ALB and CloudFront (HTTPS) |
| Azure Key Vault | AWS Secrets Manager (`research-workbench/app`) |
| Azure Files (SQLite and reports) | Amazon EFS mounted at `/app/data` |
| Azure Monitor and Log Analytics | CloudWatch Logs, two alarms and a dashboard |

```mermaid
flowchart TD
    Dev[Local development] --> Git[git push] --> Repo[GitHub repository]
    Repo --> Actions[GitHub Actions CI/CD]
    Vars[GitHub secrets and variables] --> Actions
    Actions --> OIDC[AWS login via OIDC] --> Build[Docker build and push] --> ECR
    ECR --> ECS[ECS Fargate]
    Secrets[Secrets Manager] --> ECS
    Users --> CF[CloudFront HTTPS] --> ALB[Internal ALB] --> ECS
    ECS --> EFS[(EFS: SQLite and reports)]
    ECS --> CW[CloudWatch]
```

## First-time setup

1. Create the `research-workbench-bootstrap` stack from `bootstrap.yaml` (needs `CAPABILITY_NAMED_IAM`).
2. Put `GROQ_API_KEY` and `TAVILY_API_KEY` into the `research-workbench/app` secret, keeping `JWT_SECRET`.
3. Set the GitHub secret and variables listed above, then run the workflow once to push an image.
4. Create the `research-workbench-app` stack from `app.yaml` with that image URI.
5. Set the `APP_URL` variable to the stack's `Url` output.

After that, every push to `main` tests, builds and deploys. To try a branch, open
**Actions → CI/CD → Run workflow** and pick the branch.

## Operating notes

- **One task only.** SQLite has a single writer, so a release stops the old task before starting the new one. Expect about a minute of downtime per deploy.
- **Rollback.** A release that fails its health check is rolled back automatically. To go back by hand, run the workflow on an older commit's branch.
- **Logs.** CloudWatch log group `/ecs/research-workbench`.
- **Secrets changed?** Force a new deployment so the task reads them again.
- **Cost.** Roughly $45 a month while running (load balancer, Fargate task, public IPv4), plus Groq usage.
- **Teardown.** `./infra/destroy.sh`
- **Rate limits** are per CloudFront edge address, so visitors behind one edge share them.
- **Without a custom domain** CloudFront reaches the load balancer over HTTP inside the VPC.
