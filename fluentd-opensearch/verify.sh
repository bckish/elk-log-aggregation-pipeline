#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -z ${DOCKER_HOST:-} || $DOCKER_HOST == unix://* ]]
[[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') == unix://* ]]
project="fluent-search-$(date +%s)-$$"
d(){ docker compose -p "$project" -f compose.yaml "$@"; }
trap 'd down -v >/dev/null 2>&1 || true' EXIT
d up -d --build search fluentd
d run --rm -T --no-deps probe python /verify.py
