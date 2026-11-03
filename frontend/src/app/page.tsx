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
        <div className="landing__eyebrow">Психологическая помощь в Казани</div>
        <h1>{platformHeading}</h1>
        <p>Выберите специалиста, познакомьтесь с его подходом и отправьте запрос на удобное время.</p>
      </header>
      <CatalogFilters format={format} date={range ? date : undefined} />
      <section aria-label="Психологи" className="catalog__list">
        {psychologists.length ? (
          psychologists.map((psychologist) => (
            <PsychologistCard key={psychologist.slug} psychologist={psychologist} />
          ))
        ) : (
          <p className="catalog__empty">По выбранным условиям специалистов не нашлось.</p>
        )}
      </section>
    </main>
  );
}
