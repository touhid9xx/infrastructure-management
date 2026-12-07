/**
 * Mock Wi-Fi clients for F9 (replaced by GET /api/v1/wifi/clients in F10).
 * Shape matches lib/api/wifi.ts wifiClientSchema exactly.
 */
export const MOCK_WIFI_CLIENTS = [
  {
    mac_address: "AA:BB:CC:DD:EE:01",
    ip_address: "192.168.10.42",
    hostname: "phone-1",
    connected_at: "2026-12-06T09:31:00Z",
    signal_strength: -55,
    ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  },
  {
    mac_address: "AA:BB:CC:DD:EE:02",
    ip_address: "192.168.10.43",
    hostname: "laptop-1",
    connected_at: "2026-12-06T09:32:30Z",
    signal_strength: -62,
    ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  },
  {
    mac_address: "AA:BB:CC:DD:EE:03",
    ip_address: "192.168.10.44",
    hostname: "iot-sensor-07",
    connected_at: "2026-12-06T09:40:12Z",
    signal_strength: -81,
    ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  },
  {
    mac_address: "AA:BB:CC:DD:EE:04",
    ip_address: "192.168.10.45",
    hostname: "tablet-anna",
    connected_at: "2026-12-06T09:45:03Z",
    signal_strength: -70,
    ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  },
  {
    mac_address: "AA:BB:CC:DD:EE:05",
    ip_address: "192.168.10.46",
    hostname: "smart-tv-living",
    connected_at: "2026-12-06T09:52:47Z",
    signal_strength: -48,
    ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  },
];
