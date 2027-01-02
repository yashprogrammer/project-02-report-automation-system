#!/bin/bash
# Delete the whole Azure deployment so that billing stops.
# This permanently removes all accounts, research sessions and reports.
set -euo pipefail
GROUP="${1:-rg-research-workbench}"

read -r -p "Type 'destroy' to delete resource group $GROUP: " answer
[ "$answer" = "destroy" ] || { echo "Cancelled."; exit 1; }

VAULT=$(az keyvault list -g "$GROUP" --query '[0].name' -o tsv)
az group delete -n "$GROUP" --yes
# A deleted vault keeps its name reserved until purged.
[ -z "$VAULT" ] || az keyvault purge -n "$VAULT"
echo "Done."
