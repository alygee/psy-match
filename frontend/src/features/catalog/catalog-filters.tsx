import Link from "next/link";

const FORMAT_OPTIONS = [
  { value: "", label: "Любой формат" },
  { value: "online", label: "Онлайн" },
  { value: "offline", label: "Очно" },
];

export function CatalogFilters({ format, date }: { format?: string; date?: string }) {
  const filtered = Boolean(format || date);
  return (
    <form className="catalog-filters" method="get" action="/">
      <fieldset className="segmented">
        <legend className="visually-hidden">Формат встречи</legend>
        {FORMAT_OPTIONS.map((option) => (
          <label key={option.value}>
            <input type="radio" name="format" value={option.value} defaultChecked={(format ?? "") === option.value} />
            <span>{option.label}</span>
          </label>
        ))}
      </fieldset>
      <label className="field field--inline">
        <span>Дата</span>
        <input type="date" name="date" defaultValue={date ?? ""} />
      </label>
      <button className="button" type="submit">Найти</button>
      {filtered ? <Link className="catalog-filters__reset" href="/">Сбросить</Link> : null}
    </form>
  );
}
