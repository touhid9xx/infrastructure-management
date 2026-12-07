# Wi-Fi client simulator container (DOCKER-D2).
# Build context is docker/lab (the simulator script lives beside this folder):
#   docker build -f docker/lab/wifi-client/Dockerfile -t wifi-client-sim docker/lab
# Run via root compose profile: docker compose --profile wifi-lab up -d wifi-client-sim
# confluent-kafka publishes manylinux wheels only (no musl) — slim it is.
FROM python:3.12-slim

RUN pip install --no-cache-dir confluent-kafka

COPY simulate_wifi_client.py /app/simulate_wifi_client.py

ENV PYTHONUNBUFFERED=1

CMD ["python", "/app/simulate_wifi_client.py"]
