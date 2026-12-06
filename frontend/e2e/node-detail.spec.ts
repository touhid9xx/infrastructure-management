import { expect, test, type Page } from "@playwright/test";

/**
 * F5 gate: capability-gated tabs. Node A (net+compute+san) shows Network/
 * Compute/Storage but not OS; Node B (os only) shows the inverse. Drift
 * badge and relationships panel come from mocked B4/future-drift contracts.
 */
const NODE_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const NODE_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const OTHER = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";

function node(id: string, name: string, capabilities: string[]): Record<string, unknown> {
  return {
    id,
    name,
    vendor: "cisco_ios",
    model: "Catalyst 9300",
    tenant_id: "t1",
    mgmt_endpoint: `https://${name}.example.com`,
    status: "up",
    capabilities,
    labels: {},
    created_at: "2026-12-06T00:00:00Z",
  };
}

async function mockNodeApi(page: Page): Promise<void> {
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    const nodes: Record<string, Record<string, unknown>> = {
      [NODE_A]: node(NODE_A, "sw-core-01", ["net", "compute", "san"]),
      [NODE_B]: node(NODE_B, "win-app-01", ["os"]),
    };

    const fulfill = async (status: number, body: unknown): Promise<void> => {
      await route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    };

    if (path === `/api/v1/nodes/${NODE_A}` || path === `/api/v1/nodes/${NODE_B}`) {
      const id = path.split("/").pop() ?? "";
      await fulfill(200, nodes[id]);
      return;
    }
    if (path === `/api/v1/nodes/${NODE_A}/relationships`) {
      await fulfill(200, [
        {
          id: "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
          from_node_id: NODE_A,
          to_node_id: OTHER,
          relationship_type: "uplink",
          metadata: { port: "Gi1/0/1" },
        },
      ]);
      return;
    }
    if (path === `/api/v1/nodes/${NODE_B}/relationships`) {
      await fulfill(200, []);
      return;
    }
    if (path === "/api/v1/drift") {
      const nodeId = url.searchParams.get("node_id");
      if (nodeId === NODE_A) {
        await fulfill(200, [
          {
            id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            node_id: NODE_A,
            capability: "net",
            field: "vlan.name",
            desired: "prod",
            actual: "legacy",
            severity: "warn",
            detected_at: "2026-12-06T00:00:00Z",
            resolved_at: null,
          },
          {
            id: "ffffffff-ffff-4fff-8fff-ffffffffffff",
            node_id: NODE_A,
            capability: "san",
            field: "volume.size_gib",
            desired: 100,
            actual: 10,
            severity: "critical",
            detected_at: "2026-12-06T00:00:00Z",
            resolved_at: null,
          },
        ]);
        return;
      }
      await fulfill(200, []);
      return;
    }
    await fulfill(404, {
      error: { code: "not_found", message: "not found", request_id: "test" },
    });
  });
}

test("capability tabs render for net+compute+san node, OS tab absent", async ({ page }) => {
  await mockNodeApi(page);
  await page.goto(`/nodes/${NODE_A}`);

  await expect(page.getByTestId("node-detail")).toBeVisible();
  await expect(page.getByTestId("node-tab-overview")).toBeVisible();
  await expect(page.getByTestId("node-tab-network")).toBeVisible();
  await expect(page.getByTestId("node-tab-compute")).toBeVisible();
  await expect(page.getByTestId("node-tab-storage")).toBeVisible();
  await expect(page.getByTestId("node-tab-events")).toBeVisible();
  await expect(page.getByTestId("node-tab-metrics")).toBeVisible();
  await expect(page.getByTestId("node-tab-os")).toHaveCount(0);
});

test("tab switching shows the matching panel", async ({ page }) => {
  await mockNodeApi(page);
  await page.goto(`/nodes/${NODE_A}`);
  await expect(page.getByTestId("node-detail")).toBeVisible();

  await page.getByTestId("node-tab-network").click();
  await expect(page.getByTestId("node-panel-network")).toBeVisible();

  await page.getByTestId("node-tab-storage").click();
  await expect(page.getByTestId("node-panel-storage")).toBeVisible();

  await page.getByTestId("node-tab-metrics").click();
  await expect(page.getByTestId("node-panel-metrics")).toBeVisible();
});

test("drift badge counts open findings and relationships render", async ({ page }) => {
  await mockNodeApi(page);
  await page.goto(`/nodes/${NODE_A}`);

  await expect(page.getByTestId("node-drift-badge")).toContainText("2 drift findings");
  const relationships = page.getByTestId("node-relationships");
  await expect(relationships).toBeVisible();
  await expect(relationships).toContainText("uplink");
  await expect(relationships).toContainText("port=Gi1/0/1");
});

test("os-only node shows OS tab and hides network/compute/storage", async ({ page }) => {
  await mockNodeApi(page);
  await page.goto(`/nodes/${NODE_B}`);

  await expect(page.getByTestId("node-detail")).toBeVisible();
  await expect(page.getByTestId("node-tab-os")).toBeVisible();
  await expect(page.getByTestId("node-tab-network")).toHaveCount(0);
  await expect(page.getByTestId("node-tab-compute")).toHaveCount(0);
  await expect(page.getByTestId("node-tab-storage")).toHaveCount(0);
  await expect(page.getByTestId("node-drift-badge")).toContainText("No drift");
});
