#!/bin/bash
# Runs once, on an empty data directory. One role per job, and each one can do only that job.
set -euo pipefail

password() { cat "/run/secrets/$1"; }

psql -v ON_ERROR_STOP=1 \
  -v n8n="$(password db_n8n)" -v office="$(password db_office)" -v reader="$(password db_reader)" <<'SQL'
CREATE ROLE n8n    LOGIN PASSWORD :'n8n';
CREATE ROLE office LOGIN PASSWORD :'office' CONNECTION LIMIT 20;
CREATE ROLE reader LOGIN PASSWORD :'reader' CONNECTION LIMIT 5;
CREATE DATABASE n8n OWNER n8n;
CREATE DATABASE office;
REVOKE CONNECT ON DATABASE n8n, office, postgres FROM PUBLIC;
GRANT CONNECT ON DATABASE n8n TO n8n;
GRANT CONNECT ON DATABASE office TO office, reader;
SQL
