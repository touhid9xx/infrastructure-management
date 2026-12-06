import { NodeDetailClient } from "@/components/nodes/node-detail-client";

export default async function NodeDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <NodeDetailClient id={id} />
    </section>
  );
}
