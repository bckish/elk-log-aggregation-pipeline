#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
project="alloy-lab-$(date +%s)-$$"
export LAB_GRAFANA_PASSWORD=$(openssl rand -hex 24)
d(){ docker compose --project-name "$project" "$@"; }
trap 'd down -v >/dev/null 2>&1 || true' EXIT
d up -d loki alloy grafana
d run --rm -T --no-deps probe python /verify.py
