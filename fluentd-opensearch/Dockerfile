FROM fluentd:v1.19.4-debian-1.0@sha256:fb4e1deac4edad76800a2106a83dedbb36b4b5595062675b8e7076f21ccc26e6
USER root
RUN gem install fluent-plugin-opensearch --version 1.1.8 --no-document
USER fluent
COPY fluent.conf /fluentd/etc/fluent.conf
