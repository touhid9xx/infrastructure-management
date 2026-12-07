import { expect, test } from "@playwright/test";

/**
 * F7 gate: assistant drawer proposes an intent (mocked POST), the card shows
 * it, and "Create request" hands off into the prefilled submit form —
 * asserting the advisory-only path (no direct execute anywhere).
 */
const REQUEST_ID = "f7f7f7f7-7777-4777-8777-777777777777";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/assistant/query", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        proposal: {
          capability: "net",
          vendor: "cisco_ios",
          action: "create_vlan",
          intent: { vlan_id: 42, name: "prod" },
          rationale: "VLAN 42 isolates production traffic on the core switch.",
          model_version: "qwen2:1.5b",
        },
        advisory_only: true,
      }),
    });
  });

  await page.route("**/api/v1/requests**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === "GET" && url.pathname === "/api/v1/requests") {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
      return;
    }
    if (request.method() === "POST" && url.pathname === "/api/v1/requests") {
      await route.fulfill({
        status: 202,
        contentType: "application/json",
        body: JSON.stringify({
          request_id: REQUEST_ID,
          state: "PENDING_APPROVAL",
          tenant_id: "t1",
          capability: "net",
          vendor: "cisco_ios",
          action: "create_vlan",
          idempotency_key: "assistant-e2e-1",
          created_at: "2026-12-06T00:00:00Z",
        }),
      });
      return;
    }
    if (request.method() === "GET" && url.pathname.startsWith("/api/v1/requests/")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: REQUEST_ID,
          tenant_id: "t1",
          requester: "alice@example.com",
          capability: "net",
          vendor: "cisco_ios",
          action: "create_vlan",
          intent: { vlan_id: 42, name: "prod" },
          state: "PENDING_APPROVAL",
          idempotency_key: "assistant-e2e-1",
          model_version: "",
          created_at: "2026-12-06T00:00:00Z",
          updated_at: "2026-12-06T00:00:00Z",
          steps: [],
        }),
      });
      return;
    }
    await route.fulfill({
      status: 404,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "not_found", message: "nf", request_id: "t" } }),
    });
  });
});

test("assistant proposal card appears and create-request prefills the form", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("assistant-drawer")).toHaveCount(0);

  await page.getByTestId("assistant-open-button").click();
  await expect(page.getByTestId("assistant-drawer")).toBeVisible();

  await page
    .getByTestId("assistant-query-input")
    .fill("Create VLAN 42 for production on the core switch");
  await page.getByTestId("assistant-send").click();

  const card = page.getByTestId("proposed-intent-card");
  await expect(card).toBeVisible();
  await expect(card).toContainText("cisco_ios");
  await expect(card).toContainText("create_vlan");
  await expect(card).toContainText("VLAN 42 isolates");
  await expect(card).toContainText("qwen2:1.5b");

  await page.getByTestId("proposed-intent-create-request").click();

  await page.waitForURL("**/requests");
  await expect(page.getByTestId("request-submit-form")).toBeVisible();
  await expect(page.locator("#req-vendor")).toHaveValue("cisco_ios");
  await expect(page.locator("#req-action")).toHaveValue("create_vlan");
  await expect(page.locator("#req-capability")).toHaveValue("net");
  // Textareas expose their content via value, not textContent.
  await expect
    .poll(async () => page.locator("#req-intent").inputValue())
    .toContain('"vlan_id": 42');

  // The handoff lands on the normal submit path — submitting works from here.
  await page.getByLabel("Requester").fill("alice@example.com");
  await page.getByTestId("request-submit-button").click();
  await expect(page.getByText(`Request ${REQUEST_ID} submitted`)).toBeVisible();
});

test("assistant drawer closes without creating anything", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("assistant-open-button").click();
  await expect(page.getByTestId("assistant-drawer")).toBeVisible();

  await page.keyboard.press("Escape");
  await expect(page.getByTestId("assistant-drawer")).toHaveCount(0);
  await expect(page.getByTestId("proposed-intent-card")).toHaveCount(0);
});
