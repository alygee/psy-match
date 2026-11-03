import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { fetchPsychologist } from "@/features/catalog/api";
import { formatLabels, formatList, formatPrice, formatSlotTime } from "@/features/catalog/format";
import { buildProfileMetadata } from "@/features/profile/metadata";
import { siteUrl } from "@/lib/site";

export const dynamic = "force-dynamic";

type Params = Promise<{ slug: string }>;

const loadProfile = cache(fetchPsychologist);

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const profile = await loadProfile((await params).slug);
  return profile ? buildProfileMetadata(profile, siteUrl) : { title: "Профиль не найден" };
}

export default async function PsychologistPage({ params }: { params: Params }) {
  const profile = await loadProfile((await params).slug);
  if (!profile) notFound();

  return (
    <main className="workspace">
      <article className="panel">
        <Link className="back-link" href="/">← Все специалисты</Link>
        <h1>{profile.display_name}</h1>
        <dl className="profile-facts">
          <div><dt>Стоимость</dt><dd>{formatPrice(profile.price_rub)}</dd></div>
          <div><dt>Формат</dt><dd>{formatList(profile.formats)}</dd></div>
          <div><dt>Район</dt><dd>{profile.neighborhood}</dd></div>
        </dl>
        <p className="profile-bio">{profile.bio}</p>
        <section className="profile-slots">
          <h2>Свободное время</h2>
          <p className="panel__intro">Время указано по Москве (совпадает с Казанью).</p>
          {profile.slots.length ? (
            <ul>
              {profile.slots.map((slot) => (
                <li key={slot.id}>
                  <span>{formatSlotTime(slot.starts_at)}</span>
                  <span className="slot-format">{formatLabels[slot.format]}</span>
                  <Link
                    className="button button--secondary"
                    href={`/requests/new?psychologist=${profile.slug}&slot=${slot.id}`}
                    aria-label={`Записаться на ${formatSlotTime(slot.starts_at)}`}
                  >
                    Записаться
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p>Свободных окон пока нет.</p>
          )}
        </section>
      </article>
    </main>
  );
}
