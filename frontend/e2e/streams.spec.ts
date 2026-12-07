import { expect, test, type Page } from "@playwright/test";

/**
 * F6 gate: EventSource is stubbed via addInitScript (real SSE in B4 routes
 * is proven backend-side; here we assert the UI reacts to frames).
 * Drift API is mocked at the browser edge with a mutable store.
 */
const ENFORCE_REQUEST_ID = "99999999-9999-4999-8999-999999999999";
const NODE_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

function stubEventSource(): void {
  interface Listener {
    (event: MessageEvent): void;
  }
  class FakeEventSource {
    onopen: ((event: Event) => void) | null = null;
    onerror: ((event: Event) => void) | null = null;
    closed = false;
    private readonly listeners = new Map<string, Listener[]>();

    constructor(public url: string) {
      instances.push(this);
      setTimeout(() => {
        this.onopen?.(new Event("open"));
      }, 0);
    }

    addEventListener(type: string, listener: Listener): void {
      const existing = this.listeners.get(type) ?? [];
      existing.push(listener);
      this.listeners.set(type, existing);
    }

    removeEventListener(type: string, listener: Listener): void {
      const existing = this.listeners.get(type) ?? [];
      this.listeners.set(
        type,
        existing.filter((candidate) => candidate !== listener),
      );
    }

    close(): void {
      this.closed = true;
    }

    dispatch(type: string, data: string): void {
      const event = new MessageEvent(type, { data });
      for (const listener of this.listeners.get(type) ?? []) {
        listener(event);
      }
    }
  }

  const instances: FakeEventSource[] = [];
  const win = window as unknown as Record<string, unknown>;
  win.__sseInstances = instances;
  win.__sseDispatch = (type: string, data: string): number => {
    for (const source of instances) {
      if (!source.closed) {
        source.dispatch(type, data);
      }
    }
    return instances.length;
  };
  (window as unknown as Record<string, unknown>).EventSource =
    FakeEventSource as unknown as typeof EventSource;
}

async function dispatchSse(page: Page, type: string, data: unknown): Promise<number> {
  return page.evaluate(
    ([eventType, payload]) => {
      const dispatch = (
        window as unknown as Record<string, unknown>
      ).__sseDispatch as (name: string, data: string) => number;
      return dispatch(eventType, payload);
    },
    [type, JSON.stringify(data)] as [string, string],
  );
}

interface Finding {
  id: string;
  node_id: string;
  capability: string;
  field: string;
  desired: unknown;
  actual: unknown;
  severity: string;
  detected_at: string;
  resolved_at: string | null;
}

function finding(overrides: Partial<Finding>): Finding {
  return {
    id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
    node_id: NODE_A,
    capability: "net",
    field: "vendor",
    desired: "cisco_ios",
    actual: "juniper",
    severity: "warn",
    detected_at: "2026-12-06T00:00:00Z",
    resolved_at: null,
    ...overrides,
  };
}

async function mockDriftApi(page: Page, initial: Finding[]): Promise<void> {
  const store = { findings: initial.map((item) => ({ ...item })) };
  await page.route("**/api/v1/drift**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const fulfill = async (status: number, body: unknown): Promise<void> => {
      await route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    };
    if (request.method() === "GET" && url.pathname === "/api/v1/drift") {
      await fulfill(200, store.findings);
      return;
    }
    if (request.method() === "POST" && url.pathname.endsWith("/resolve")) {
      const body = JSON.parse(request.postData() ?? "{}") as { resolution?: string };
      const id = url.pathname.split("/")[4] ?? "";
      const target = store.findings.find((item) => item.id === id);
      if (!target) {
        await fulfill(404, { error: { code: "not_found", message: "nf", request_id: "t" } });
        return;
      }
      let provisioningRequestId: string | null = null;
      if (body.resolution === "accept_actual") {
        target.resolved_at = "2026-12-06T01:00:00Z";
      } else {
        provisioningRequestId = ENFORCE_REQUEST_ID;
      }
      await fulfill(200, { finding: target, provisioning_request_id: provisioningRequestId });
      return;
    }
    await fulfill(404, { error: { code: "not_found", message: "nf", request_id: "t" } });
  });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(stubEventSource);
});

test("metrics stream connecting shows live indicator and chart reacts to frames", async ({
  page,
}) => {
  await mockDriftApi(page, []);
  await page.goto("/");

  await expect(page.getByTestId("metrics-chart")).toBeVisible();
  await expect(page.getByTestId("live-indicator")).toContainText("Connected");

  const sources = await dispatchSse(page, "metrics", {
    node_id: NODE_A,
    node_name: "sw-core-01",
    capabilities: ["net"],
    sys_uptime: "1000",
  });
  expect(sources).toBeGreaterThan(0);
  await dispatchSse(page, "metrics", {
    node_id: NODE_A,
    node_name: "sw-core-01",
    capabilities: ["net", "compute"],
    sys_uptime: "2000",
  });

  await expect(page.getByTestId("metrics-chart").locator("canvas")).toBeVisible();
  await expect(page.getByTestId("live-indicator")).toContainText("Connected");
});

test("drift list renders findings and accept-actual resolves", async ({ page }) => {
  await mockDriftApi(page, [finding({})]);
  await page.goto("/drift");

  await expect(page.getByTestId("drift-list")).toBeVisible();
  await expect(page.getByTestId("drift-list")).toContainText("vendor");
  await expect(page.getByTestId("drift-list")).toContainText("juniper");

  await page.getByTestId("drift-accept-actual").first().click();

  await expect(page.getByTestId("drift-empty")).toBeVisible();
});

test("enforce-desired creates a provisioning request and toasts its id", async ({ page }) => {
  await mockDriftApi(page, [finding({})]);
  await page.goto("/drift");

  await expect(page.getByTestId("drift-list")).toBeVisible();
  await page.getByTestId("drift-enforce-desired").first().click();

  await expect(page.getByText(`Enforcement request ${ENFORCE_REQUEST_ID} created`)).toBeVisible();
});
