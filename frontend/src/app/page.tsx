import Link from "next/link";

import { fetchPsychologists } from "@/features/catalog/api";
import { CatalogFilters } from "@/features/catalog/catalog-filters";
import { dayRange } from "@/features/catalog/format";
import { PsychologistCard } from "@/features/catalog/psychologist-card";
import { platformHeading } from "@/lib/platform-content";

export const dynamic = "force-dynamic";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function single(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

export default async function Home({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const rawFormat = single(params.format);
  const format = rawFormat === "online" || rawFormat === "offline" ? rawFormat : undefined;
  const date = single(params.date);
  const range = date ? dayRange(date) : null;
  const psychologists = await fetchPsychologists({ format, ...range });

  return (
    <main className="catalog">
      <header className="catalog__hero">
        
        <h1>{platformHeading}</h1>
        <ol className="steps" aria-label="Как записаться"><li>Выберите специалиста</li><li>Отметьте удобное время</li><li>Оставьте имя и контакт — без регистрации</li></ol>
      </header>
      <CatalogFilters format={format} date={date} dateInvalid={Boolean(date) && !range} />
      <p className="catalog__count">{psychologists.length ? `Найдено специалистов: ${psychologists.length}` : ""}</p>
      <section aria-label="Психологи" className="catalog__list">
        {psychologists.length ? (
          psychologists.map((psychologist) => (
            <PsychologistCard key={psychologist.slug} psychologist={psychologist} />
          ))
        ) : (
          <p className="catalog__empty">
            {format || range
              ? <>На эти условия свободных специалистов нет. Попробуйте другую дату или <Link href="/">сбросьте фильтры</Link>.</>
              : "Специалисты скоро появятся. Загляните чуть позже."}
          </p>
        )}
      </section>
    </main>
  );
}
