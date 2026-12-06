# Lab host image for the Containerlab topology (nfs1 / iscsi1 / host1 roles).
# Build: docker build -t infra-lab-host:latest docker/lab/host
FROM ubuntu:24.04

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      nfs-ganesha rpcbind tgt iproute2 iputils-ping net-tools procps openssh-server \
 && rm -rf /var/lib/apt/lists/*

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
