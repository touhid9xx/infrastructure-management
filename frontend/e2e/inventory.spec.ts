import { expect, test } from "@playwright/test";

/** F2 gate: mock table renders, skeleton toggle works, empty state reachable. */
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

  await toggle.click();
  await expect(page.getByTestId("inventory-empty")).toBeVisible();
  await expect(page.getByTestId("inventory-table")).toHaveCount(0);

  await toggle.click();
  await expect(page.getByTestId("inventory-table")).toBeVisible();
  await expect(page.getByTestId("inventory-empty")).toHaveCount(0);
});
