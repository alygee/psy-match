"use client";

import { useEffect, useId, useRef, useState } from "react";

import { isoToRuDate, maskRuDate, parseRuDate } from "./format";

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
const MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"];

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function isoOf(year: number, month: number, day: number): string {
  return `${year}-${pad(month + 1)}-${pad(day)}`;
}

/** Сегодня по Москве в формате YYYY-MM-DD. */
function todayIso(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Moscow" }).format(new Date());
}

type Props = {
  value: string;
  onChange: (value: string) => void;
  invalid?: boolean;
  describedBy?: string;
  name?: string;
};

/** Поле ДД.ММ.ГГГГ с календарём, который открывается по клику. */
export function DatePicker({ value, onChange, invalid = false, describedBy, name }: Props) {
  const [open, setOpen] = useState(false);
  const today = todayIso();
  const selected = parseRuDate(value);
  const base = selected ?? today;
  const [view, setView] = useState({ year: +base.slice(0, 4), month: +base.slice(5, 7) - 1 });
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const dialogId = useId();

  function show() {
    const current = parseRuDate(value) ?? todayIso();
    setView({ year: +current.slice(0, 4), month: +current.slice(5, 7) - 1 });
    setOpen(true);
  }

  useEffect(() => {
    if (!open) return;
    function onPointer(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        input.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function shiftMonth(delta: number) {
    setView(({ year, month }) => {
      const next = new Date(Date.UTC(year, month + delta, 1));
      return { year: next.getUTCFullYear(), month: next.getUTCMonth() };
    });
  }

  function pick(iso: string) {
    onChange(isoToRuDate(iso));
    setOpen(false);
    input.current?.focus();
  }

  const firstWeekday = (new Date(Date.UTC(view.year, view.month, 1)).getUTCDay() + 6) % 7;
  const daysInMonth = new Date(Date.UTC(view.year, view.month + 1, 0)).getUTCDate();
  const cells: (string | null)[] = [
    ...Array.from({ length: firstWeekday }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => isoOf(view.year, view.month, i + 1)),
  ];
  const canGoBack = isoOf(view.year, view.month, 1) > `${today.slice(0, 8)}01`;

  return (
    <div className="date-picker" ref={root}>
      <input
        aria-controls={open ? dialogId : undefined}
        aria-describedby={describedBy}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-invalid={invalid || undefined}
        autoComplete="off"
        inputMode="numeric"
        maxLength={10}
        name={name}
        onChange={(event) => onChange(maskRuDate(event.target.value))}
        onClick={show}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            show();
          }
        }}
        placeholder="дд.мм.гггг"
        role="combobox"
        ref={input}
        type="text"
        value={value}
      />
      <button aria-label="Открыть календарь" className="date-picker__toggle" onClick={() => (open ? setOpen(false) : show())} tabIndex={-1} type="button">
        <svg aria-hidden="true" viewBox="0 0 20 20" width="18" height="18"><rect x="3" y="4.5" width="14" height="12" rx="2" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M3 8.5h14M7 3v3M13 3v3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
      </button>
      {open && (
        <div aria-label="Выбор даты" aria-modal="false" className="date-picker__popup" id={dialogId} role="dialog">
          <div className="date-picker__head">
            <button aria-label="Предыдущий месяц" className="date-picker__nav" disabled={!canGoBack} onClick={() => shiftMonth(-1)} type="button">‹</button>
            <span aria-live="polite">{MONTHS[view.month]} {view.year}</span>
            <button aria-label="Следующий месяц" className="date-picker__nav" onClick={() => shiftMonth(1)} type="button">›</button>
          </div>
          <div className="date-picker__grid" role="grid">
            {WEEKDAYS.map((day) => <span className="date-picker__weekday" key={day} role="columnheader">{day}</span>)}
            {cells.map((iso, index) =>
              iso ? (
                <button
                  aria-label={isoToRuDate(iso)}
                  aria-pressed={iso === selected}
                  className={`date-picker__day${iso === today ? " is-today" : ""}${iso === selected ? " is-selected" : ""}`}
                  disabled={iso < today}
                  key={iso}
                  onClick={() => pick(iso)}
                  type="button"
                >
                  {+iso.slice(8)}
                </button>
              ) : (
                <span key={`empty-${index}`} />
              ),
            )}
          </div>
          <div className="date-picker__foot">
            <button className="link-button" onClick={() => pick(today)} type="button">Сегодня</button>
            {value && <button className="link-button date-picker__clear" onClick={() => { onChange(""); setOpen(false); }} type="button">Очистить</button>}
          </div>
        </div>
      )}
    </div>
  );
}
