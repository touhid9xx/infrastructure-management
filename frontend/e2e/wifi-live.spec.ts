import { expect, test, type Page } from "@playwright/test";

/**
 * F10 gate: real clients query + SSE join/left updates the TanStack cache
 * in place (prepend/remove) with toasts — no refresh. EventSource stubbed
 * via addInitScript; the clients endpoint is browser-edge mocked.
 */
const AP_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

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

const PHONE = {
  mac_address: "AA:BB:CC:DD:EE:01",
  ip_address: "192.168.10.42",
  hostname: "phone-1",
  connected_at: "2026-12-06T09:31:00Z",
  signal_strength: -55,
  ap_id: AP_ID,
};

const LAPTOP = {
  mac_address: "AA:BB:CC:DD:EE:02",
  ip_address: "192.168.10.43",
  hostname: "laptop-1",
  connected_at: "2026-12-06T09:32:30Z",
  signal_strength: -62,
  ap_id: AP_ID,
};

test.beforeEach(async ({ page }) => {
  await page.addInitScript(stubEventSource);
  await page.route("**/api/v1/wifi/clients*", async (route) => {
    await route.fulfill({
      contentType: "application/json",
      body: JSON.stringify([PHONE]),
    });
  });
});

test("SSE join prepends to the cache and toasts; leave removes and toasts", async ({ page }) => {
  await page.goto("/wifi-clients");

  await expect(page.getByTestId("wifi-client-row")).toHaveCount(1);
  await expect(page.getByTestId("wifi-live-indicator")).toContainText("Live");

  const sources = await dispatchSse(page, "infra.wifi.client_joined", LAPTOP);
  expect(sources).toBeGreaterThan(0);

  await expect(page.getByTestId("wifi-client-row")).toHaveCount(2);
  await expect(page.getByTestId("wifi-client-row").first()).toContainText("laptop-1");
  await expect(page.getByText("New device joined: laptop-1")).toBeVisible();

  await dispatchSse(page, "infra.wifi.client_left", PHONE);

  await expect(page.getByTestId("wifi-client-row")).toHaveCount(1);
  await expect(page.getByTestId("wifi-clients-table")).not.toContainText("phone-1");
  await expect(page.getByText("Device left: phone-1")).toBeVisible();
  await expect(page.getByTestId("wifi-live-indicator")).toContainText("Live");
});
