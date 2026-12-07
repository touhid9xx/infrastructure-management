import { expect, test, type Page } from "@playwright/test";

/**
 * F8 journey: inventory -> node detail -> submit request -> approve ->
 * provisioning completes -> drift enforce (creates request) -> accept.
 * One stateful browser-edge mock over the B4/B6 contracts.
 */
const NODE_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const REQUEST_ID = "11111111-1111-4111-8111-111111111111";
const ENFORCE_ID = "22222222-2222-4222-8222-222222222222";
const FINDING_ID = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";

interface StoredRequest {
  id: string;
  state: string;
  action: string;
  [key: string]: unknown;
}

function fullRequest(id: string, state: string, action: string): StoredRequest {
  return {
    id,
    tenant_id: "t1",
    requester: "alice@example.com",
    capability: "net",
    vendor: "cisco_ios",
    action,
    intent: { vlan_id: 42 },
    state,
    idempotency_key: `idem-${id.slice(0, 8)}`,
    model_version: "",
    created_at: "2026-12-06T00:00:00Z",
    updated_at: "2026-12-06T00:00:00Z",
    steps: [],
  };
}

const NODE = {
  id: NODE_ID,
  name: "sw-core-01",
  vendor: "cisco_ios",
  model: "Catalyst 9300",
  tenant_id: "t1",
  mgmt_endpoint: "https://sw-core-01.example.com",
  status: "up",
  capabilities: ["net", "os"],
  labels: {},
  created_at: "2026-12-06T00:00:00Z",
};

async function mockPlatformApi(page: Page): Promise<void> {
  const store: { requests: StoredRequest[]; findingResolved: boolean } = {
    requests: [],
    findingResolved: false,
  };
  const finding = {
    id: FINDING_ID,
    node_id: NODE_ID,
    capability: "net",
    field: "vendor",
    desired: "cisco_ios",
    actual: "juniper",
    severity: "warn",
    detected_at: "2026-12-06T00:00:00Z",
    resolved_at: null as string | null,
  };

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const fulfill = async (status: number, body: unknown): Promise<void> => {
      await route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    };
    const submitShape = (req: StoredRequest): Record<string, unknown> => ({
      request_id: req.id,
      state: req.state,
      tenant_id: req.tenant_id,
      capability: req.capability,
      vendor: req.vendor,
      action: req.action,
      idempotency_key: req.idempotency_key,
      created_at: req.created_at,
    });

    if (method === "GET" && path === "/api/v1/inventory") {
      await fulfill(200, [NODE]);
      return;
    }
    if (method === "GET" && path === `/api/v1/nodes/${NODE_ID}`) {
      await fulfill(200, NODE);
      return;
    }
    if (method === "GET" && path === `/api/v1/nodes/${NODE_ID}/relationships`) {
      await fulfill(200, []);
      return;
    }
    if (method === "GET" && path === "/api/v1/drift") {
      await fulfill(200, [{ ...finding, resolved_at: store.findingResolved ? "2026-12-06T01:00:00Z" : null }]);
      return;
    }
    if (method === "POST" && path === `/api/v1/drift/${FINDING_ID}/resolve`) {
      const body = JSON.parse(request.postData() ?? "{}") as { resolution?: string };
      if (body.resolution === "accept_actual") {
        store.findingResolved = true;
        await fulfill(200, {
          finding: { ...finding, resolved_at: "2026-12-06T01:00:00Z" },
          provisioning_request_id: null,
        });
        return;
      }
      const created = fullRequest(ENFORCE_ID, "PENDING_APPROVAL", "enforce_desired");
      store.requests.push(created);
      await fulfill(200, { finding, provisioning_request_id: ENFORCE_ID });
      return;
    }
    if (method === "POST" && path === "/api/v1/requests") {
      const created = fullRequest(REQUEST_ID, "PENDING_APPROVAL", "create_vlan");
      store.requests = [created, ...store.requests];
      await fulfill(202, submitShape(created));
      return;
    }
    if (method === "POST" && path === `/api/v1/requests/${REQUEST_ID}/approve`) {
      const target = store.requests.find((req) => req.id === REQUEST_ID);
      if (target) {
        target.state = "PROVISIONING"; // worker picks it up instantly in the mock world
      }
      await fulfill(202, submitShape({ ...fullRequest(REQUEST_ID, "APPROVING", "create_vlan") }));
      return;
    }
    if (method === "GET" && path === "/api/v1/requests") {
      await fulfill(200, store.requests);
      return;
    }
    if (method === "GET" && path.startsWith("/api/v1/requests/")) {
      const id = path.split("/").pop() ?? "";
      const found = store.requests.find((req) => req.id === id);
      if (!found) {
        await fulfill(404, { error: { code: "not_found", message: "nf", request_id: "t" } });
        return;
      }
      if (found.state === "PROVISIONING") {
        found.state = "COMPLETED"; // simulate the worker finishing between polls
      }
      await fulfill(200, found);
      return;
    }
    await fulfill(404, { error: { code: "not_found", message: "nf", request_id: "t" } });
  });
}

test("full journey: inventory -> node -> request -> approve -> provision -> drift", async ({
  page,
}) => {
  await mockPlatformApi(page);

  // Inventory -> node detail (drift badge shows the open finding)
  await page.goto("/inventory");
  await page.getByTestId("inventory-table").locator("a").first().click();
  await expect(page.getByTestId("node-detail")).toBeVisible();
  await expect(page.getByTestId("node-drift-badge")).toContainText("1 drift finding");
  await expect(page.getByTestId("node-tab-network")).toBeVisible();

  // Requests: submit through the gate
  await page.goto("/requests");
  await page.getByLabel("Requester").fill("alice@example.com");
  await page.getByTestId("request-submit-button").click();
  await page.waitForURL(`**/requests/${REQUEST_ID}`);
  await expect(page.getByTestId("request-state-badge")).toHaveText("PENDING_APPROVAL");

  // Approve -> worker completes it (mock flips PROVISIONING -> COMPLETED on poll)
  await page.getByTestId("request-approve").click();
  await expect(page.getByTestId("request-state-badge")).toHaveText("COMPLETED", {
    timeout: 15_000,
  });
  await expect(page.getByTestId("request-stepper").locator('[data-state="done"]').last()).toContainText(
    "Completed",
  );

  // Drift: enforce creates a request; accept clears the remaining finding
  await page.goto("/drift");
  await expect(page.getByTestId("drift-list")).toBeVisible();
  await page.getByTestId("drift-enforce-desired").first().click();
  await expect(
    page.getByText(`Enforcement request ${ENFORCE_ID} created`),
  ).toBeVisible();

  await page.goto(`/requests/${ENFORCE_ID}`);
  await expect(page.getByTestId("request-state-badge")).toHaveText("PENDING_APPROVAL");

  await page.goto("/drift");
  await page.getByTestId("drift-accept-actual").first().click();
  await expect(page.getByTestId("drift-empty")).toBeVisible();
});

test("unknown route renders the custom not-found page", async ({ page }) => {
  await page.goto("/definitely-not-a-page");
  await expect(page.getByTestId("not-found")).toBeVisible();
  await expect(page.getByTestId("not-found")).toContainText("Page not found");
});

test("mobile viewport keeps nav, form, and tabs usable", async ({ page }) => {
  await mockPlatformApi(page);
  await page.setViewportSize({ width: 390, height: 844 });

  await page.goto("/inventory");
  await expect(page.getByTestId("inventory-table")).toBeVisible();
  await expect(page.getByRole("link", { name: "Requests" }).first()).toBeVisible();

  await page.goto("/requests");
  await expect(page.getByTestId("request-submit-form")).toBeVisible();
  await expect(page.getByTestId("request-submit-button")).toBeVisible();

  await page.goto(`/nodes/${NODE_ID}`);
  await expect(page.getByTestId("node-tab-overview")).toBeVisible();
  await expect(page.getByTestId("node-tab-network")).toBeVisible();
});
