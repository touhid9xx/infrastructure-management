import { RequestDetailClient } from "@/components/requests/request-detail-client";

export default async function RequestDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <RequestDetailClient id={id} />
    </section>
  );
}
