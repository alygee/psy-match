import Link from "next/link";
import { notFound } from "next/navigation";

import { ManageActions } from "@/features/booking/manage-actions";
import { fetchRequestStatus } from "@/features/booking/server";
import { statusText } from "@/features/booking/types";
import { fetchPsychologist } from "@/features/catalog/api";
import { formatLabels, formatSlotTime } from "@/features/catalog/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Статус запроса" };

export default async function RequestStatusPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const request = await fetchRequestStatus(token);
  if (!request) notFound();
  const text = statusText[request.status];
  const awaitingClient = request.status === "awaiting_client";
  const booked = request.status === "confirmed" || request.status === "reschedule_requested";
  const freeSlots = request.status === "confirmed"
    ? (await fetchPsychologist(request.psychologist_slug))?.slots ?? []
    : [];

  return (
    <main className="workspace">
      <section className="panel panel--narrow">
        <div className="landing__eyebrow">Запрос к {request.psychologist_name}</div>
        <h1>{text.title}</h1>
        {awaitingClient && request.alternative_proposed && (
          <p className="booking-notice">Психолог предложил другое время — проверьте его ниже.</p>
        )}
        <p className="panel__intro">{text.text}</p>
        {request.pending_slot && (
          <p className="booking-notice">
            {request.reschedule_initiator === "psychologist"
              ? `Психолог предлагает перенести на ${formatSlotTime(request.pending_slot.starts_at)}.`
              : `Вы попросили перенести на ${formatSlotTime(request.pending_slot.starts_at)}. Ждём ответа психолога.`}
            {request.reschedule_deadline_at && ` Ответ — до ${formatSlotTime(request.reschedule_deadline_at)}.`}
          </p>
        )}
        <dl className="profile-facts profile-facts--stack">
          <div><dt>Специалист</dt><dd>{request.psychologist_name}</dd></div>
          <div>
            <dt>{request.pending_slot ? "Текущее время" : "Время"}</dt>
            <dd>{formatSlotTime(request.starts_at)}</dd>
          </div>
          <div><dt>Формат</dt><dd>{formatLabels[request.format]}</dd></div>
          {booked && request.exact_address && (
            <div><dt>Адрес</dt><dd>{request.exact_address}</dd></div>
          )}
          {booked && request.format === "online" && (
            <div>
              <dt>Видеовстреча</dt>
              <dd>
                {request.meeting_url ? (
                  <a href={request.meeting_url} rel="noopener noreferrer" target="_blank">{request.meeting_url}</a>
                ) : (
                  "Ссылка появится здесь, когда психолог её добавит."
                )}
              </dd>
            </div>
          )}
        </dl>
        {awaitingClient && request.client_deadline_at && (
          <p className="request-card__deadline">Подтвердите до {formatSlotTime(request.client_deadline_at)} (по Москве).</p>
        )}
        <ManageActions token={token} request={request} freeSlots={freeSlots} />
        <p className="panel__intro">
          Сохраните ссылку на эту страницу — по ней можно проверить статус запроса.
        </p>
        <Link className="back-link" href={`/psychologists/${request.psychologist_slug}`}>К профилю специалиста</Link>
      </section>
    </main>
  );
}
