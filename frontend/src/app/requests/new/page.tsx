import Link from "next/link";

import { BookingForm } from "@/features/booking/booking-form";
import { fetchPsychologist } from "@/features/catalog/api";
import { formatLabels, formatPrice, formatSlotTime } from "@/features/catalog/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Запрос консультации" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function NewRequestPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const slug = typeof params.psychologist === "string" ? params.psychologist : "";
  const slotId = Number(params.slot);
  const profile = slug ? await fetchPsychologist(slug) : null;
  const slot = profile?.slots.find((item) => item.id === slotId);

  return (
    <main className="workspace">
      <section className="panel panel--narrow">
        {profile && slot ? (
          <>
            <Link className="back-link" href={`/psychologists/${profile.slug}`}>← {profile.display_name}</Link>
            <h1>Запрос консультации</h1>
            <dl className="booking-summary">
              <div><dt>Специалист</dt><dd>{profile.display_name}</dd></div>
              <div><dt>Время</dt><dd>{formatSlotTime(slot.starts_at)}</dd></div>
              <div><dt>Формат</dt><dd>{formatLabels[slot.format]}</dd></div>
              <div><dt>Стоимость</dt><dd>{formatPrice(profile.price_rub)}, оплата напрямую психологу</dd></div>
            </dl>
            <p className="panel__intro">Регистрация не нужна. Оставьте имя и один способ связи — психолог подтвердит время в течение трёх рабочих часов.</p>
            <BookingForm slot={slot} psychologistSlug={profile.slug} />
          </>
        ) : (
          <>
            <h1>Это время недоступно</h1>
            <p className="panel__intro">Возможно, его уже выбрал другой клиент.</p>
            <Link className="button" href={profile ? `/psychologists/${profile.slug}` : "/"}>
              Выбрать другое время
            </Link>
          </>
        )}
      </section>
    </main>
  );
}
