#!/usr/bin/env bash
# Prints the credentials n8n needs, built from ./secrets. n8n encrypts them with its own key when it
# stores them, so they never sit in the repository or in a workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
env_value() { sed -n "s/^$1=//p" .env | tail -1; }

cat <<JSON
[
  {
    "id": "officedatabase01",
    "name": "Office database",
    "type": "postgres",
    "data": {
      "host": "postgres", "port": 5432, "database": "office", "user": "office",
      "password": "$(cat secrets/db_office)", "ssl": "disable", "maxConnections": 10
    }
  },
  {
    "id": "policytoken00001",
    "name": "Policy token",
    "type": "httpHeaderAuth",
    "data": { "name": "Authorization", "value": "Bearer $(cat secrets/policy_token)" }
  },
  {
    "id": "officemail000001",
    "name": "Office mail",
    "type": "smtp",
    "data": { "host": "$(env_value SMTP_HOST)", "port": $(env_value SMTP_PORT), "secure": false, "disableStartTls": true, "user": "", "password": "" }
  }
]
JSON
