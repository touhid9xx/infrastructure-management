import { expect, test } from "@playwright/test";

/**
 * F9 gate: [WIFI] chip renders on Wi-Fi-capable inventory nodes and the
 * Wi-Fi Clients page shows the mock discovery table (MACs, IPs, hostnames).
 */
test("inventory shows the WIFI chip on Wi-Fi-capable nodes", async ({ page }) => {
  await page.route("**/api/v1/inventory*", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify([
        {
          id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
          name: "ap-01",
          vendor: "cisco_ios",
          model: "Catalyst 9800",
          tenant_id: "t1",
          mgmt_endpoint: "https://ap-01.example.com",
          status: "up",
          capabilities: ["net", "os", "wifi"],
          labels: {},
          created_at: "2026-12-06T00:00:00Z",
        },
        {
          id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
          name: "sw-core-01",
          vendor: "cisco_ios",
          model: "Catalyst 9300",
          tenant_id: "t1",
          mgmt_endpoint: "https://sw-core-01.example.com",
          status: "up",
          capabilities: ["net", "os"],
          labels: {},
          created_at: "2026-12-06T00:00:00Z",
        },
      ]),
    });
  });

  await page.goto("/inventory");
  await expect(page.getByTestId("inventory-table")).toBeVisible();
  await expect(page.getByTestId("inventory-row")).toHaveCount(2);
  await expect(page.getByTestId("capability-chip").filter({ hasText: "WIFI" })).toBeVisible();
  await expect(page.getByTestId("capability-chip").filter({ hasText: "WIFI" })).toHaveCount(1);
});

test("Wi-Fi clients page renders discovery table", async ({ page }) => {
  await page.route("**/api/v1/wifi/clients*", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify([
        { mac_address: "AA:BB:CC:DD:EE:01", ip_address: "192.168.10.42", hostname: "phone-1", connected_at: "2026-12-06T09:31:00Z", signal_strength: -55, ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
        { mac_address: "AA:BB:CC:DD:EE:02", ip_address: "192.168.10.43", hostname: "laptop-1", connected_at: "2026-12-06T09:32:30Z", signal_strength: -62, ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
        { mac_address: "AA:BB:CC:DD:EE:03", ip_address: "192.168.10.44", hostname: "iot-sensor-07", connected_at: "2026-12-06T09:40:12Z", signal_strength: -81, ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
        { mac_address: "AA:BB:CC:DD:EE:04", ip_address: "192.168.10.45", hostname: "tablet-anna", connected_at: "2026-12-06T09:45:03Z", signal_strength: -70, ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
        { mac_address: "AA:BB:CC:DD:EE:05", ip_address: "192.168.10.46", hostname: "smart-tv-living", connected_at: "2026-12-06T09:52:47Z", signal_strength: -48, ap_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
      ]),
    });
  });
  await page.goto("/wifi-clients");

  const table = page.getByTestId("wifi-clients-table");
  await expect(table).toBeVisible();
  await expect(page.getByTestId("wifi-client-row")).toHaveCount(5);
  await expect(table).toContainText("AA:BB:CC:DD:EE:01");
  await expect(table).toContainText("phone-1");
  await expect(table).toContainText("192.168.10.42");
  await expect(table).toContainText("-55 dBm");
  await expect(table).toContainText("iot-sensor-07");
  await expect(table).toContainText("-81 dBm");
});
