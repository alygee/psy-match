export function CatalogFilters({ format, date }: { format?: string; date?: string }) {
  return (
    <form className="catalog-filters" method="get" action="/">
      <label className="field">
        Формат
        <select name="format" defaultValue={format ?? ""}>
          <option value="">Любой</option>
          <option value="online">Онлайн</option>
          <option value="offline">Очно</option>
        </select>
      </label>
      <label className="field">
        Дата
        <input type="date" name="date" defaultValue={date ?? ""} />
      </label>
      <button className="button" type="submit">Показать</button>
    </form>
  );
}
