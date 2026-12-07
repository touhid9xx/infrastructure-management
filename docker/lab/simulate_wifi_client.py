"""Wi-Fi client join/leave simulator (DOCKER-D2).

Publishes infra.wifi.client_joined / client_left events to Kafka in the
exact payload shape the B8 discover use case emits, so the F10 SSE UI and
/api/v1/wifi/stream react live. Runs natively (confluent-kafka from the
backend venv) or in the wifi-client-sim container (alpine, profile wifi-lab).

Usage:
  python simulate_wifi_client.py [--bootstrap localhost:9092]
      [--ap-id <uuid>] [--cycles N (0 = forever)] [--interval 5]
Env fallbacks: KAFKA_BOOTSTRAP_SERVERS, WIFI_AP_ID, SIM_CYCLES, SIM_INTERVAL.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from typing import Any

from confluent_kafka import Producer

JOINED_TOPIC = "infra.wifi.client_joined"
LEFT_TOPIC = "infra.wifi.client_left"

# mac, ip, hostname, signal dBm
DEVICES: list[dict[str, Any]] = [
    {"mac_address": "AA:BB:CC:DD:EE:0A", "ip_address": "192.168.10.50", "hostname": "phone-sim", "signal_strength": -58},
    {"mac_address": "AA:BB:CC:DD:EE:0B", "ip_address": "192.168.10.51", "hostname": "laptop-sim", "signal_strength": -66},
    {"mac_address": "AA:BB:CC:DD:EE:0C", "ip_address": "192.168.10.52", "hostname": "iot-sim", "signal_strength": -79},
]


def make_event(topic: str, device: dict[str, Any], ap_id: str) -> dict[str, Any]:
    return {
        "event": topic,
        "ap_id": ap_id,
        "mac_address": device["mac_address"],
        "ip_address": device["ip_address"],
        "hostname": device["hostname"],
        "signal_strength": device["signal_strength"],
        "connected_at": datetime.now(UTC).isoformat(),
    }


def publish(producer: Producer, topic: str, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    producer.produce(topic, value=raw, headers=[("hostname", payload["hostname"].encode())])
    producer.poll(0)
    print(f"PUBLISHED topic={topic} hostname={payload['hostname']} mac={payload['mac_address']}", flush=True)


def run_cycle(producer: Producer, ap_id: str, interval: float) -> None:
    phone, laptop, _iot = DEVICES
    publish(producer, JOINED_TOPIC, make_event(JOINED_TOPIC, phone, ap_id))
    time.sleep(interval)
    publish(producer, JOINED_TOPIC, make_event(JOINED_TOPIC, laptop, ap_id))
    time.sleep(interval)
    publish(producer, LEFT_TOPIC, make_event(LEFT_TOPIC, phone, ap_id))
    time.sleep(interval)
    publish(producer, LEFT_TOPIC, make_event(LEFT_TOPIC, laptop, ap_id))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Simulate Wi-Fi client join/leave events.")
    parser.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    parser.add_argument("--ap-id", default=os.environ.get("WIFI_AP_ID", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"))
    parser.add_argument("--cycles", type=int, default=int(os.environ.get("SIM_CYCLES", "3")), help="0 = run forever")
    parser.add_argument("--interval", type=float, default=float(os.environ.get("SIM_INTERVAL", "5")))
    args = parser.parse_args(argv)

    producer = Producer({"bootstrap.servers": args.bootstrap, "client.id": "wifi-client-simulator"})
    cycle = 0
    try:
        while args.cycles == 0 or cycle < args.cycles:
            cycle += 1
            print(f"--- cycle {cycle} ap={args.ap_id} ---", flush=True)
            run_cycle(producer, args.ap_id, args.interval)
            producer.flush(10)
            if args.cycles > 0 and cycle >= args.cycles:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("stopped by operator", flush=True)
    finally:
        remaining = producer.flush(10)
        if remaining:
            print(f"WARNING: {remaining} message(s) still undelivered at exit", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
