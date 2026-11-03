import Link from "next/link";
import { notFound } from "next/navigation";

import { fetchRequestStatus } from "@/features/booking/server";
import { statusText } from "@/features/booking/types";
import { formatLabels, formatSlotTime } from "@/features/catalog/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Статус запроса" };

export default async function RequestStatusPage({ params }: { params: Promise<{ token: string }> }) {
  const request = await fetchRequestStatus((await params).token);
  if (!request) notFound();
  const text = statusText[request.status];

  return (
    <main className="workspace">
      <section className="panel panel--narrow">
        <div className="landing__eyebrow">Статус запроса</div>
        <h1>{text.title}</h1>
        <p className="panel__intro">{text.text}</p>
        <dl className="profile-facts profile-facts--stack">
          <div><dt>Специалист</dt><dd>{request.psychologist_name}</dd></div>
          <div><dt>Время</dt><dd>{formatSlotTime(request.starts_at)}</dd></div>
          <div><dt>Формат</dt><dd>{formatLabels[request.format]}</dd></div>
        </dl>
        <p className="panel__intro">
          Сохраните ссылку на эту страницу — по ней можно проверить статус запроса.
        </p>
        <Link className="back-link" href={`/psychologists/${request.psychologist_slug}`}>К профилю специалиста</Link>
      </section>
    </main>
  );
}
