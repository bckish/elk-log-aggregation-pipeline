# ELK Log Aggregation Pipeline

A local observability lab that collects JSON application logs with Filebeat, indexes them in Elasticsearch, and explores them in Kibana.

## Architecture

`log generator -> shared volume -> Filebeat -> Elasticsearch -> Kibana`

## Run locally

```bash
docker compose up --build
```

Open [http://localhost:5601](http://localhost:5601), create a data view for `portfolio-logs-*`, and use `@timestamp` as the time field.

## Verify ingestion

```bash
curl http://localhost:9200/portfolio-logs-*/_count
```

Stop the stack with `docker compose down -v`.

## What this demonstrates

- Structured JSON logging
- Log shipping decoupled from the application
- Searchable operational events for incident investigation

This repository is a local demonstration. Production deployments should add authentication, TLS, retention management, and resource limits.

## Independent Alloy and Loki lab

```bash
bash alloy-loki/verify.sh
```

This exercise runs Grafana Alloy v1.22.0 and Loki 3.7.0 in an isolated Compose project with no published host ports or access to actual application or machine logs. A verifier creates two synthetic JSON events in a temporary shared volume; Alloy tails the file, extracts the low-cardinality `level` label and sends the records to Loki. The verifier waits for ingestion, checks both messages, then runs a LogQL label filter and expects only the error message. Containers and their test volume are removed on exit.

Verified 29 November 2026: both events reached the local Loki query API and the error-only filter returned the expected synthetic error. The same test now runs Grafana 13.3.2 with a generated administrator password and provisions the Loki datasource and a two-panel dashboard from version-controlled files; its authenticated datasource proxy returned an error count of exactly one. No Grafana Cloud or other paid service was used. The dashboard provisioning and queries were verified through the API, not visual screenshots. See the [Loki local Docker guide](https://grafana.com/docs/loki/latest/setup/install/docker/) and [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).

## Independent OpenSearch lab

```bash
bash opensearch/verify.sh
```

OpenSearch 3.10.1 runs in a disposable private Compose network with no host ports, using 512 MiB Java heap and synthetic JSON data. Security is disabled for the isolated evaluation only. The verification defines strict typed mappings, indexes three test records, filters one exact checkout error, and verifies a level aggregation of two errors and one info event. Verified 29 November 2026: all indexing, filter and aggregation checks passed. Production authentication, TLS, retention, dashboards and actual log forwarding are separate milestones. See [OpenSearch Docker installation](https://docs.opensearch.org/latest/install-and-configure/install-opensearch/docker/).
