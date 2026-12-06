/**
 * Mock inventory for F2 (static shell). Shape mirrors the B4
 * GET /api/v1/inventory contract so F3 can swap this array for the typed
 * TanStack Query response without touching the table markup.
 */
export type CapabilityCode = "net" | "compute" | "san" | "nas" | "os";

export type NodeStatusCode = "up" | "down" | "warn" | "unreachable";

export interface InventoryNode {
  id: string;
  name: string;
  vendor: string;
  model: string;
  tenantId: string;
  mgmtEndpoint: string;
  status: NodeStatusCode;
  capabilities: CapabilityCode[];
}

export const MOCK_INVENTORY_NODES: InventoryNode[] = [
  {
    id: "node-sw-core-01",
    name: "sw-core-01",
    vendor: "cisco_ios",
    model: "Catalyst 9300",
    tenantId: "t1",
    mgmtEndpoint: "https://sw-core-01.example.com",
    status: "up",
    capabilities: ["net", "os"],
  },
  {
    id: "node-hv-lab-01",
    name: "hv-lab-01",
    vendor: "libvirt",
    model: "QEMU/KVM host",
    tenantId: "t1",
    mgmtEndpoint: "qemu+ssh://hv-lab-01.example.com/system",
    status: "up",
    capabilities: ["compute", "os"],
  },
  {
    id: "node-san-01",
    name: "san-array-01",
    vendor: "netapp_ontap",
    model: "AFF A250",
    tenantId: "t1",
    mgmtEndpoint: "https://san-array-01.example.com",
    status: "warn",
    capabilities: ["san"],
  },
  {
    id: "node-nas-01",
    name: "nas-01",
    vendor: "netapp_ontap",
    model: "FAS 2750 + VM host",
    tenantId: "t1",
    mgmtEndpoint: "https://nas-01.example.com",
    status: "up",
    capabilities: ["nas", "compute"],
  },
  {
    id: "node-rtr-edge-01",
    name: "rtr-edge-01",
    vendor: "cisco_ios",
    model: "ISR 4451",
    tenantId: "prod",
    mgmtEndpoint: "https://rtr-edge-01.example.com",
    status: "down",
    capabilities: ["net"],
  },
  {
    id: "node-win-app-01",
    name: "win-app-01",
    vendor: "windows_winrm",
    model: "Windows Server 2022",
    tenantId: "prod",
    mgmtEndpoint: "https://win-app-01.example.com:5986",
    status: "up",
    capabilities: ["os", "compute"],
  },
];
