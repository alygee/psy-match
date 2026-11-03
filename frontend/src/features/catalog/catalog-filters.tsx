"use client";

import Link from "next/link";
import { useState } from "react";

import { DatePicker } from "./date-picker";
import { isoToRuDate, parseRuDate } from "./format";

const FORMAT_OPTIONS = [
  { value: "", label: "Любой формат" },
  { value: "online", label: "Онлайн" },
  { value: "offline", label: "Очно" },
];

type Props = { format?: string; date?: string; dateInvalid?: boolean };

export function CatalogFilters({ format, date, dateInvalid = false }: Props) {
  const initial = date ? (/^\d{4}-/.test(date) ? isoToRuDate(date) : date) : "";
  const [dateText, setDateText] = useState(initial);
  const [invalid, setInvalid] = useState(dateInvalid);
  const filtered = Boolean(format || date);

  return (
    <form
      className="catalog-filters"
      method="get"
      action="/"
      onSubmit={(event) => {
        if (dateText && !parseRuDate(dateText)) {
          event.preventDefault();
          setInvalid(true);
        }
      }}
    >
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
        <DatePicker
          describedBy={invalid ? "date-error" : undefined}
          invalid={invalid}
          name={dateText ? "date" : undefined}
          onChange={(next) => {
            setDateText(next);
            setInvalid(false);
          }}
          value={dateText}
        />
      </label>
      <button className="button" type="submit">Найти</button>
      {filtered ? <Link className="catalog-filters__reset" href="/">Сбросить</Link> : null}
      {invalid ? <p className="catalog-filters__error" id="date-error" role="alert">Введите дату в формате ДД.ММ.ГГГГ, например 04.11.2026.</p> : null}
    </form>
  );
}
