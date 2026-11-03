import Link from "next/link";

import { formatList, formatPrice, formatSlotTime } from "./format";
import type { PublicPsychologist } from "./types";

export function PsychologistCard({ psychologist }: { psychologist: PublicPsychologist }) {
  return (
    <article className="psy-card">
      <h2>
        <Link href={`/psychologists/${psychologist.slug}`}>{psychologist.display_name}</Link>
      </h2>
      <p className="psy-card__meta">
        {formatList(psychologist.formats)} · {formatPrice(psychologist.price_rub)} · {psychologist.neighborhood}
      </p>
      <p className="psy-card__bio">{psychologist.bio}</p>
      <p className="psy-card__next">
        {psychologist.next_available_at
          ? `Ближайшее время: ${formatSlotTime(psychologist.next_available_at)}`
          : "Свободных окон пока нет"}
      </p>
    </article>
  );
}
