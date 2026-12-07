import { expect, test, type Page } from "@playwright/test";

/**
 * F2 shell states, now over the F3 live query: the API is stubbed at the
 * browser edge so toggle behaviour is deterministic (the real route lands
 * in BACKEND-B4; inventory-live.spec.ts covers query/filter semantics).
 */
const MOCK_NODES = [
  {
    id: "11111111-1111-4111-8111-111111111111",
    name: "sw-core-01",
    vendor: "cisco_ios",
    model: "Catalyst 9300",
    tenant_id: "t1",
    mgmt_endpoint: "https://sw-core-01.example.com",
    status: "up",
    capabilities: ["net", "os", "wifi"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
  {
    id: "22222222-2222-4222-8222-222222222222",
    name: "nas-01",
    vendor: "netapp_ontap",
    model: "FAS 2750",
    tenant_id: "t1",
    mgmt_endpoint: "https://nas-01.example.com",
    status: "up",
    capabilities: ["nas", "compute"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
  {
    id: "33333333-3333-4333-8333-333333333333",
    name: "san-array-01",
    vendor: "netapp_ontap",
    model: "AFF A250",
    tenant_id: "t2",
    mgmt_endpoint: "https://san-array-01.example.com",
    status: "warn",
    capabilities: ["san"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
  {
    id: "44444444-4444-4444-8444-444444444444",
    name: "hv-lab-01",
    vendor: "libvirt",
    model: "QEMU/KVM host",
    tenant_id: "t2",
    mgmt_endpoint: "qemu+ssh://hv-lab-01.example.com/system",
    status: "up",
    capabilities: ["compute", "os"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
  {
    id: "55555555-5555-4555-8555-555555555555",
    name: "rtr-edge-01",
    vendor: "cisco_ios",
    model: "ISR 4451",
    tenant_id: "prod",
    mgmt_endpoint: "https://rtr-edge-01.example.com",
    status: "down",
    capabilities: ["net"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
  {
    id: "66666666-6666-4666-8666-666666666666",
    name: "win-app-01",
    vendor: "windows_winrm",
    model: "Windows Server 2022",
    tenant_id: "prod",
    mgmt_endpoint: "https://win-app-01.example.com:5986",
    status: "up",
    capabilities: ["os", "compute"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  },
];

async function mockInventory(page: Page): Promise<void> {
  await page.route("**/api/v1/inventory*", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify(MOCK_NODES),
    });
  });
}

test.beforeEach(async ({ page }) => {
  await mockInventory(page);
});

test("inventory page renders mock table with capability chips", async ({ page }) => {
  await page.goto("/inventory");

  const table = page.getByTestId("inventory-table");
  await expect(table).toBeVisible();
  await expect(table.locator("tbody tr")).toHaveCount(6);
  await expect(page.getByTestId("capability-chip").first()).toBeVisible();
  await expect(page.getByTestId("inventory-empty")).toHaveCount(0);
});

test("skeleton toggle swaps table for skeleton rows and back", async ({ page }) => {
  await page.goto("/inventory");
  const toggle = page.getByTestId("inventory-skeleton-toggle");
  await expect(toggle).toBeVisible();
  await expect(page.getByTestId("inventory-table")).toBeVisible();

  await toggle.click();
  await expect(page.getByTestId("inventory-skeleton")).toBeVisible();
  await expect(page.getByTestId("inventory-table")).toHaveCount(0);

  await toggle.click();
  await expect(page.getByTestId("inventory-table")).toBeVisible();
  await expect(page.getByTestId("inventory-skeleton")).toHaveCount(0);
});

test("empty-state toggle shows the empty panel and back", async ({ page }) => {
  await page.goto("/inventory");
  const toggle = page.getByTestId("inventory-empty-toggle");
  await expect(toggle).toBeVisible();
  await expect(page.getByTestId("inventory-table")).toBeVisible();

  await toggle.click();
  await expect(page.getByTestId("inventory-empty")).toBeVisible();
  await expect(page.getByTestId("inventory-table")).toHaveCount(0);

  await toggle.click();
  await expect(page.getByTestId("inventory-table")).toBeVisible();
  await expect(page.getByTestId("inventory-empty")).toHaveCount(0);
});
