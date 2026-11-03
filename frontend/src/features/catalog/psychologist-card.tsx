import Link from "next/link";

import { Avatar } from "./avatar";
import { formatLabels, formatPrice, formatSlotTime } from "./format";
import type { PublicPsychologist } from "./types";

export function PsychologistCard({ psychologist }: { psychologist: PublicPsychologist }) {
  const href = `/psychologists/${psychologist.slug}`;
  return (
    <article className="psy-card">
      <Avatar name={psychologist.display_name} photoUrl={psychologist.photo_url} />
      <div className="psy-card__body">
        <h2>
          <Link href={href}>{psychologist.display_name}</Link>
        </h2>
        <ul className="tags" aria-label="Условия">
          {psychologist.video_embed_url ? <li className="tags__video">Есть видео</li> : null}
          {psychologist.formats.map((format) => <li key={format}>{formatLabels[format]}</li>)}
          <li>{psychologist.neighborhood}</li>
        </ul>
        <p className="psy-card__bio">{psychologist.bio}</p>
      </div>
      <div className="psy-card__aside">
        <p className="psy-card__price">{formatPrice(psychologist.price_rub)}<span> за сессию</span></p>
        {psychologist.next_available_at ? (
          <p className="psy-card__next">
            <span>Ближайшее окно</span>
            {formatSlotTime(psychologist.next_available_at)}
          </p>
        ) : (
          <p className="psy-card__next psy-card__next--none">Свободных окон пока нет</p>
        )}
        <Link className="button button--secondary" href={href}>
          {psychologist.next_available_at ? "Выбрать время" : "Открыть профиль"}
        </Link>
      </div>
    </article>
  );
}
