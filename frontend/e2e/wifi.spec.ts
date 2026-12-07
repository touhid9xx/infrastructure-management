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

test("Wi-Fi clients page renders mock discovery table", async ({ page }) => {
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
