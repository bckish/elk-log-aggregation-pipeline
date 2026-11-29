#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
project="alloy-lab-$(date +%s)-$$"
d(){ docker compose --project-name "$project" "$@"; }
trap 'd down -v >/dev/null 2>&1 || true' EXIT
d up -d loki alloy
d run --rm -T --no-deps probe python /verify.py
