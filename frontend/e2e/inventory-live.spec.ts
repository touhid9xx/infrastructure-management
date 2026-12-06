import { expect, test, type Page } from "@playwright/test";

/**
 * F3 gate: live-query semantics over a browser-edge mock of
 * GET /api/v1/inventory (the B4 contract). Row render, capability filter
 * query wiring, tenant-filter empty state, and error+retry recovery.
 */
function node(overrides: Record<string, unknown>): Record<string, unknown> {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    name: "sw-core-01",
    vendor: "cisco_ios",
    model: "Catalyst 9300",
    tenant_id: "t1",
    mgmt_endpoint: "https://sw-core-01.example.com",
    status: "up",
    capabilities: ["net"],
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
    ...overrides,
  };
}

const NAS_NODE = node({
  id: "22222222-2222-4222-8222-222222222222",
  name: "nas-01",
  vendor: "netapp_ontap",
  model: "FAS 2750",
  mgmt_endpoint: "https://nas-01.example.com",
  capabilities: ["nas", "compute"],
});

async function mockByFilters(page: Page, seenUrls: string[]): Promise<void> {
  await page.route("**/api/v1/inventory*", async (route) => {
    const url = new URL(route.request().url());
    seenUrls.push(url.toString());
    const capability = url.searchParams.get("capability");
    const tenant = url.searchParams.get("tenant_id");
    let body: unknown[] = [node({}), NAS_NODE];
    if (capability === "nas") {
      body = [NAS_NODE];
    } else if (tenant === "t9") {
      body = [];
    }
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(body) });
  });
}

test("inventory rows render from the mocked live API", async ({ page }) => {
  const seenUrls: string[] = [];
  await mockByFilters(page, seenUrls);

  await page.goto("/inventory");

  await expect(page.getByTestId("inventory-row")).toHaveCount(2);
  await expect(page.getByTestId("inventory-table")).toContainText("sw-core-01");
  await expect(page.getByTestId("inventory-table")).toContainText("nas-01");
  await expect(page.getByTestId("inventory-filter-capability")).toBeVisible();
  await expect(page.getByTestId("inventory-filter-tenant")).toBeVisible();
  expect(seenUrls.some((url) => url.includes("/api/v1/inventory"))).toBe(true);
});

test("capability filter re-queries with capability param", async ({ page }) => {
  const seenUrls: string[] = [];
  await mockByFilters(page, seenUrls);

  await page.goto("/inventory");
  await expect(page.getByTestId("inventory-row")).toHaveCount(2);

  await page.getByTestId("inventory-filter-capability").selectOption("nas");

  await expect(page.getByTestId("inventory-row")).toHaveCount(1);
  await expect(page.getByTestId("inventory-table")).toContainText("nas-01");
  await expect
    .poll(() => seenUrls.some((url) => url.includes("capability=nas")))
    .toBe(true);
});

test("tenant filter with no matches shows the empty state", async ({ page }) => {
  const seenUrls: string[] = [];
  await mockByFilters(page, seenUrls);

  await page.goto("/inventory");
  await expect(page.getByTestId("inventory-row")).toHaveCount(2);

  await page.getByTestId("inventory-filter-tenant").fill("t9");

  await expect(page.getByTestId("inventory-empty")).toBeVisible();
  await expect(page.getByTestId("inventory-row")).toHaveCount(0);
  await expect
    .poll(() => seenUrls.some((url) => url.includes("tenant_id=t9")))
    .toBe(true);
});

test("API error shows error panel and retry recovers", async ({ page }) => {
  let fail = true;
  await page.route("**/api/v1/inventory*", async (route) => {
    if (fail) {
      await route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "internal_error", message: "boom", request_id: "r-1" },
        }),
      });
      return;
    }
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify([node({})]),
    });
  });

  await page.goto("/inventory");
  await expect(page.getByTestId("inventory-error")).toBeVisible();

  fail = false;
  await page.getByTestId("inventory-retry").click();

  await expect(page.getByTestId("inventory-row")).toHaveCount(1);
  await expect(page.getByTestId("inventory-error")).toHaveCount(0);
});
