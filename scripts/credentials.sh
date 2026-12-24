#!/usr/bin/env bash
# Prints the credentials n8n needs, built from ./secrets. n8n encrypts them with its own key when it
# stores them, so they never sit in the repository or in a workflow.
set -euo pipefail
cd "$(dirname "$0")/.."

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
    "data": { "host": "mailpit", "port": 1025, "secure": false, "disableStartTls": true, "user": "", "password": "" }
  }
]
JSON
