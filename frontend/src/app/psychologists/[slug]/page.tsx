import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { fetchPsychologist } from "@/features/catalog/api";
import { Avatar } from "@/features/catalog/avatar";
import { formatClock, formatLabels, formatList, formatPrice, groupByDay } from "@/features/catalog/format";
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
  const days = groupByDay(profile.slots);

  return (
    <main className="workspace">
      <div className="profile">
        <article className="profile__main">
          <Link className="back-link" href="/">← Все специалисты</Link>
          <div className="profile__head">
            <Avatar large name={profile.display_name} photoUrl={profile.photo_url} />
            <h1>{profile.display_name}</h1>
          </div>
          <dl className="profile-facts">
            <div><dt>Стоимость сессии</dt><dd>{formatPrice(profile.price_rub)}</dd></div>
            <div><dt>Формат</dt><dd>{formatList(profile.formats)}</dd></div>
            <div><dt>Район</dt><dd>{profile.neighborhood}</dd></div>
          </dl>
          <h2 className="profile__subhead">О специалисте</h2>
          <p className="profile-bio">{profile.bio}</p>
          {profile.video_embed_url && (
            <section className="profile-video" aria-labelledby="video-title">
              <h2 className="profile__subhead" id="video-title">Видеознакомство</h2>
              <div className="profile-video__frame">
                <iframe
                  allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                  allowFullScreen
                  loading="lazy"
                  referrerPolicy="strict-origin-when-cross-origin"
                  src={profile.video_embed_url}
                  title={`Видео: ${profile.display_name} о себе`}
                />
              </div>
            </section>
          )}
        </article>

        <aside className="profile-slots" aria-labelledby="slots-title">
          <h2 id="slots-title">Записаться</h2>
          <p className="profile-slots__hint">Выберите время — оно закрепится за вами, пока психолог подтверждает запрос. Время московское (как в Казани).</p>
          {days.length ? (
            days.map(({ day, items }) => (
              <section className="slot-day" key={day}>
                <h3>{day}</h3>
                <ul className="slot-grid">
                  {items.map((slot) => (
                    <li key={slot.id}>
                      <Link
                        className="slot-chip"
                        href={`/requests/new?psychologist=${profile.slug}&slot=${slot.id}`}
                        aria-label={`Записаться на ${day}, ${formatClock(slot.starts_at)}, ${formatLabels[slot.format]}`}
                      >
                        <strong>{formatClock(slot.starts_at)}</strong>
                        <span>{formatLabels[slot.format]}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            ))
          ) : (
            <p className="profile-slots__empty">Свободных окон пока нет. Загляните позже или выберите <Link href="/">другого специалиста</Link>.</p>
          )}
        </aside>
      </div>
    </main>
  );
}
