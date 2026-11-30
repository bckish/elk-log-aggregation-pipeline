#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -z ${DOCKER_HOST:-} || $DOCKER_HOST == unix://* ]]
[[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') == unix://* ]]
project="search-ha-$(date +%s)-$$"
d(){ docker compose -p "$project" "$@"; }
trap 'd down --volumes --remove-orphans' EXIT
d up -d search1 search2 search3
leader=$(d run --rm probe python /verify.py seed)
[[ $leader =~ ^search[123]$ ]]
d stop "$leader"
test -z "$(d ps --status running -q "$leader")"
d run --rm probe python /verify.py failover "$leader"
