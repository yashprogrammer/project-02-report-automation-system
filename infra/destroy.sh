#!/bin/bash
# Delete everything this deployment created, so that billing stops.
# This permanently removes all accounts, research sessions and reports.
set -euo pipefail
REGION="${AWS_REGION:-us-east-1}"

read -r -p "Type 'destroy' to delete Research Workbench in $REGION: " answer
[ "$answer" = "destroy" ] || { echo "Cancelled."; exit 1; }

aws cloudformation delete-stack --region "$REGION" --stack-name research-workbench-app
echo "Deleting the application stack (CloudFront takes several minutes)..."
aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name research-workbench-app

# Force-delete the secret first so a later redeploy can reuse its name immediately.
aws secretsmanager delete-secret --region "$REGION" --secret-id research-workbench/app \
  --force-delete-without-recovery > /dev/null || true
aws cloudformation delete-stack --region "$REGION" --stack-name research-workbench-bootstrap
aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name research-workbench-bootstrap

# The pipeline registers task definitions outside CloudFormation; they are free but tidy them up.
for arn in $(aws ecs list-task-definitions --region "$REGION" --family-prefix research-workbench \
  --query 'taskDefinitionArns[]' --output text); do
  aws ecs deregister-task-definition --region "$REGION" --task-definition "$arn" > /dev/null
done
echo "Done. Nothing from Research Workbench is left running."
