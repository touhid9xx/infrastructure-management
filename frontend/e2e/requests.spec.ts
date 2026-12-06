import { expect, test, type Page } from "@playwright/test";

/**
 * F4 gate: submit form (RHF+Zod) -> 202 + toast with request_id -> detail
 * stepper; list -> approve -> stepper advances; reject path. The B4 HTTP
 * contract is mocked at the browser edge (real routes verified in B4).
 */
// Fresh UUID (not any real backend id) so a mock-escape can never pass silently.
const REQUEST_ID = "f2f2f2f2-2222-4222-8222-222222222222";

interface StoredRequest {
  state: string;
  [key: string]: unknown;
}

function fullRequest(state: string): StoredRequest {
  return {
    id: REQUEST_ID,
    tenant_id: "t1",
    requester: "alice@example.com",
    capability: "net",
    vendor: "cisco_ios",
    action: "create_vlan",
    intent: { vlan_id: 42 },
    state,
    idempotency_key: "idem-test-0001",
    model_version: "",
    created_at: "2026-12-06T00:00:00Z",
    updated_at: "2026-12-06T00:00:00Z",
    steps: [],
  };
}

function submitShape(state: string): Record<string, unknown> {
  return {
    request_id: REQUEST_ID,
    state,
    tenant_id: "t1",
    capability: "net",
    vendor: "cisco_ios",
    action: "create_vlan",
    idempotency_key: "idem-test-0001",
    created_at: "2026-12-06T00:00:00Z",
  };
}

async function mockRequestsApi(page: Page, seedState: string | null): Promise<void> {
  const store: { request: StoredRequest | null } = {
    request: seedState === null ? null : fullRequest(seedState),
  };

  // Trailing ** is required: * does not cross "/" in Playwright globs, so
  // subpaths like /api/v1/requests/{id}/approve would escape the mock.
  await page.route("**/api/v1/requests**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    const fulfillJson = async (status: number, body: unknown): Promise<void> => {
      await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    };

    if (method === "POST" && path === "/api/v1/requests") {
      store.request = fullRequest("PENDING_APPROVAL");
      await fulfillJson(202, submitShape("PENDING_APPROVAL"));
      return;
    }
    if (method === "POST" && path.endsWith("/approve") && store.request !== null) {
      store.request.state = "APPROVING";
      await fulfillJson(202, submitShape("APPROVING"));
      return;
    }
    if (method === "POST" && path.endsWith("/reject") && store.request !== null) {
      store.request.state = "REJECTED";
      await fulfillJson(202, submitShape("REJECTED"));
      return;
    }
    if (method === "GET" && path === "/api/v1/requests") {
      await fulfillJson(
        200,
        store.request === null ? [] : [store.request],
      );
      return;
    }
    if (method === "GET" && path.startsWith("/api/v1/requests/") && store.request !== null) {
      await fulfillJson(200, store.request);
      return;
    }
    await fulfillJson(404, {
      error: { code: "not_found", message: "not found", request_id: "test" },
    });
  });
}

test("submit form creates a request, toasts its id, and lands on the stepper", async ({
  page,
}) => {
  await mockRequestsApi(page, null);
  await page.goto("/requests");

  await expect(page.getByTestId("request-submit-form")).toBeVisible();
  await page.getByLabel("Requester").fill("alice@example.com");
  await page.getByTestId("request-submit-button").click();

  await expect(page.getByText(`Request ${REQUEST_ID} submitted`)).toBeVisible();
  await page.waitForURL(`**/requests/${REQUEST_ID}`);
  await expect(page.getByTestId("request-stepper")).toBeVisible();
  await expect(page.getByTestId("request-state-badge")).toHaveText("PENDING_APPROVAL");
  await expect(page.getByTestId("request-stepper").locator('[data-state="current"]')).toContainText(
    "Pending approval",
  );
});

test("list -> detail -> approve advances the stepper", async ({ page }) => {
  await mockRequestsApi(page, "PENDING_APPROVAL");
  await page.goto("/requests");

  await expect(page.getByTestId("request-list")).toBeVisible();
  await expect(page.getByTestId("request-state-badge")).toHaveText("PENDING_APPROVAL");

  await page.getByTestId("request-list").locator("a").first().click();
  await page.waitForURL(`**/requests/${REQUEST_ID}`);
  await expect(page.getByTestId("request-stepper")).toBeVisible();

  await page.getByTestId("request-approve").click();

  await expect(page.getByTestId("request-state-badge")).toHaveText("APPROVING");
  await expect(page.getByTestId("request-stepper").locator('[data-state="current"]')).toContainText(
    "Approving",
  );
  await expect(page.getByTestId("request-approve")).toBeDisabled();
});

test("reject moves the stepper to the rejected terminal state", async ({ page }) => {
  await mockRequestsApi(page, "PENDING_APPROVAL");
  await page.goto(`/requests/${REQUEST_ID}`);

  await expect(page.getByTestId("request-stepper")).toBeVisible();
  await page.getByTestId("request-reject").click();

  await expect(page.getByTestId("request-state-badge")).toHaveText("REJECTED");
  await expect(page.getByTestId("request-stepper").locator('[data-state="error"]')).toContainText(
    "Rejected",
  );
});
