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

## Fluentd to OpenSearch ingestion

```bash
bash fluentd-opensearch/verify.sh
```

The optional Compose project builds a digest-pinned Fluentd 1.19.4 image with OpenSearch output plugin 1.1.8. A private HTTP input accepts bounded synthetic JSON events tagged `checkout.events`; the output writes to one fixed index with event ID as the document ID, a bounded memory buffer and retry count. The target index uses strict mappings. Other tags are discarded. No host ports, production logs, cloud endpoints or secret values are involved.

Verified 30 November 2026: four delivered events (one identical replay) yielded exactly three unique OpenSearch documents, matching identifiers and messages and an aggregation of two errors and one info event. This is a local unauthenticated educational pipeline, not a production secure collector, durable buffer, replay guarantee or managed OpenSearch deployment. CI repeats the integration.

## Actual Kubernetes pod logs using Alloy and Loki

```bash
kind create cluster --name alloy-logs --image kindest/node:v1.34.3 --kubeconfig ./logs.kubeconfig
bash kubernetes-alloy/verify.sh ./logs.kubeconfig
kind delete cluster --name alloy-logs --kubeconfig ./logs.kubeconfig
```

The script runs Alloy 1.22.0 and Loki 3.7.0 in a unique local namespace. Alloy uses the Kubernetes log API with a namespaced Role granting pod discovery and pod-log reads only in that namespace, and a relabel rule selects the synthetic checkout pod. An actual non-root HTTP workload emits fixed JSON stdout records for one success and one simulated error. The isolated probe calls those endpoints and queries Loki.

Verified 30 November 2026: namespace-local pod log access was allowed, access in an unrelated namespace was denied, and Loki returned the two actual pod events with exactly one error through the Alloy label filter. No Docker socket, host filesystem, real application logs, external endpoint or cloud cluster was accessed. CI repeats the full Kind test. Production retention, access controls, TLS and multi-node scaling remain outside this lab.
## Three-node local OpenSearch recovery

```bash
bash ha-opensearch/verify.sh
```

Three actual OpenSearch 3.10.1 nodes use separate data volumes on an internal disposable Docker network. The verifier waits for a green cluster, creates a one-shard/two-replica synthetic index, requires all three shard copies for two writes, identifies and stops the active cluster manager, then checks two surviving nodes, a new manager, active primary shards and the exact original records. It writes a third record requiring both surviving copies and verifies all three in sorted order.

Verified 30 November 2026: manager election, expected yellow state with the third replica unavailable, preserved original records and replicated post-election write passed. Security is disabled only inside the isolated synthetic lab, with no published ports. This does not demonstrate managed OpenSearch, TLS/authentication, multi-AZ resilience or production recovery time. The project containers and data volumes are removed after each test.

## Defensive Falco audit-event and Falcosidekick monitoring

```bash
bash falco/verify.sh
```

Real Falco 0.45.2 loads the version-pinned Kubernetes audit source plugin 0.18.0; falcoctl verifies the plugin artifact signature during the image build. The userspace-only rule watches a deliberately benign configuration creation in a fictional namespace. The script sends three fabricated audit events over the internal network; two normal controls are intentionally not matched. Actual Falcosidekick 2.35.1 forwards the matched alert to an in-memory local receiver and the verifier checks its rule, source, priority and exact synthetic object fields.

Verified 30 November 2026: one expected configuration-review alert reached the receiver; the normal read and unrelated namespace control produced none. The test uses no privileged container, syscall driver, host mount, actual audit log, external notification or automatic remediation. It demonstrates the audit-plugin alert pipeline, not kernel/eBPF runtime detection or production alert coverage. See [Falco Kubernetes audit event source](https://falco.org/docs/concepts/event-sources/plugins/kubernetes-audit/).
