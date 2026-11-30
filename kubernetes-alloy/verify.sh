#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: verify.sh LOCAL_KIND_KUBECONFIG' >&2; exit 2; }
cfg=$1
root=$(cd "$(dirname "$0")" && pwd)
k(){ kubectl --kubeconfig "$cfg" "$@"; }
context=$(k config current-context)
server=$(k config view --minify -o jsonpath='{.clusters[0].cluster.server}')
[[ $context == kind-* && $server == https://127.0.0.1:* ]] || { echo 'Disposable local Kind only' >&2; exit 2; }
ns="alloy-log-$(date +%s)-$$"
k create namespace "$ns"
trap 'k delete namespace "$ns" --wait=false >/dev/null 2>&1 || true' EXIT
k -n "$ns" create configmap loki --from-file=loki.yaml="$root/../alloy-loki/loki.yaml"
sed "s/LAB_NAMESPACE/$ns/g" "$root/config.alloy" | k -n "$ns" create configmap alloy --from-file=config.alloy=/dev/stdin
k -n "$ns" create configmap checkout --from-file=app.py="$root/app.py"
k -n "$ns" apply -f - <<'YAML'
apiVersion: v1
kind: ServiceAccount
metadata: {name: alloy}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: {name: alloy-logs}
rules:
  - apiGroups: ['']
    resources: [pods]
    verbs: [get, list, watch]
  - apiGroups: ['']
    resources: [pods/log]
    verbs: [get]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: {name: alloy-logs}
subjects: [{kind: ServiceAccount, name: alloy}]
roleRef: {kind: Role, name: alloy-logs, apiGroup: rbac.authorization.k8s.io}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: loki}
spec:
  replicas: 1
  selector: {matchLabels: {app: loki}}
  template:
    metadata: {labels: {app: loki}}
    spec:
      automountServiceAccountToken: false
      containers:
        - name: loki
          image: grafana/loki:3.7.0
          args: [-config.file=/etc/local/loki.yaml]
          ports: [{containerPort: 3100}]
          volumeMounts: [{name: config, mountPath: /etc/local, readOnly: true}]
      volumes: [{name: config, configMap: {name: loki}}]
---
apiVersion: v1
kind: Service
metadata: {name: loki}
spec:
  selector: {app: loki}
  ports: [{port: 3100, targetPort: 3100}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: alloy}
spec:
  replicas: 1
  selector: {matchLabels: {app: alloy}}
  template:
    metadata: {labels: {app: alloy}}
    spec:
      serviceAccountName: alloy
      containers:
        - name: alloy
          image: grafana/alloy:v1.22.0
          args: [run, --storage.path=/tmp/alloy, /etc/local/config.alloy]
          volumeMounts: [{name: config, mountPath: /etc/local, readOnly: true}]
      volumes: [{name: config, configMap: {name: alloy}}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: checkout}
spec:
  replicas: 1
  selector: {matchLabels: {app: checkout-log-fixture}}
  template:
    metadata: {labels: {app: checkout-log-fixture}}
    spec:
      automountServiceAccountToken: false
      securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: RuntimeDefault}}
      containers:
        - name: checkout
          image: python:3.13-alpine
          command: [python, /fixture/app.py]
          securityContext: {allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {drop: [ALL]}}
          ports: [{containerPort: 8080}]
          readinessProbe: {httpGet: {path: /healthz, port: 8080}}
          volumeMounts: [{name: fixture, mountPath: /fixture, readOnly: true}]
      volumes: [{name: fixture, configMap: {name: checkout}}]
---
apiVersion: v1
kind: Service
metadata: {name: checkout}
spec:
  selector: {app: checkout-log-fixture}
  ports: [{port: 8080, targetPort: 8080}]
YAML
test "$(k auth can-i get pods/log --as="system:serviceaccount:$ns:alloy" -n "$ns")" = yes
test "$(k auth can-i get pods/log --as="system:serviceaccount:$ns:alloy" -n default)" = no
for app in loki alloy checkout; do k -n "$ns" rollout status "deployment/$app" --timeout=180s; done
k -n "$ns" run probe --image=python:3.13-alpine --restart=Never --command -- sleep 600
k -n "$ns" wait --for=condition=Ready pod/probe --timeout=120s
k -n "$ns" exec -i probe -- python - "$ns" < "$root/probe.py"
