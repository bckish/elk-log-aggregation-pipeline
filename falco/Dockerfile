FROM falcosecurity/falco:0.45.2-debian
RUN falcoctl index add falcosecurity https://falcosecurity.github.io/falcoctl/index.yaml && falcoctl artifact install k8saudit:0.18.0
COPY falco.yaml rules.yaml /lab/
