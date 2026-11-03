"use client";

import { FormEvent, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

interface Slot {
  id: number;
  psychologist_id: number;
  starts_at: string;
  ends_at: string;
  format: "online" | "offline";
  status: "available" | "held" | "confirmed";
  version: number;
}

function toMoscowInput(value: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Moscow", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(new Date(value));
  const part = (type: string) => parts.find((item) => item.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}T${part("hour")}:${part("minute")}`;
}

function toUtcIso(value: FormDataEntryValue | null): string {
  return typeof value === "string" ? new Date(`${value}:00+03:00`).toISOString() : "";
}

function formatSlot(value: string): string {
  return new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow", dateStyle: "medium", timeStyle: "short",
  }).format(new Date(value));
}

export default function AdminSlotEditor({ psychologistId }: { psychologistId: string }) {
  const [slots, setSlots] = useState<Slot[]>([]);
  const [loading, setLoading] = useState(true);
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    apiRequest<Slot[]>(`/admin/psychologists/${psychologistId}/slots`)
      .then((items) => { if (active) setSlots(items); })
      .catch(() => { if (active) setError("Не удалось загрузить расписание специалиста."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [psychologistId]);

  const editing = slots.find((slot) => slot.id === editingId);

  async function saveSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      starts_at: toUtcIso(form.get("starts_at")),
      ends_at: toUtcIso(form.get("ends_at")),
      format: form.get("format"),
      ...(editing ? { version: editing.version } : {}),
    };
    setError("");
    setNotice("");
    try {
      if (editing) {
        const updated = await apiRequest<Slot>(`/admin/slots/${editing.id}`, {
          method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
        });
        setSlots((current) => current.map((slot) => slot.id === updated.id ? updated : slot));
        setNotice("Изменения сохранены");
      } else {
        const created = await apiRequest<Slot>(`/admin/psychologists/${psychologistId}/slots`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
        });
        setSlots((current) => [...current, created].sort((a, b) => a.starts_at.localeCompare(b.starts_at)));
        setNotice("Интервал добавлен");
      }
      setFormOpen(false);
      setEditingId(null);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось сохранить интервал.");
    }
  }

  return (
    <section className="admin-slots">
      <h2>Расписание</h2>
      <p className="panel__intro">Удерживаемые и подтверждённые интервалы доступны только для просмотра.</p>
      {error && <p className="form__error" role="alert">{error}</p>}
      {notice && <p className="form__success" role="status">{notice}</p>}
      <button className="button button--secondary" onClick={() => { setEditingId(null); setFormOpen(true); }} type="button">Добавить интервал</button>
      {formOpen && (
        <form className="form form--grid slot-form" onSubmit={saveSlot}>
          <label className="field">Начало<input defaultValue={editing ? toMoscowInput(editing.starts_at) : ""} name="starts_at" required type="datetime-local" /></label>
          <label className="field">Окончание<input defaultValue={editing ? toMoscowInput(editing.ends_at) : ""} name="ends_at" required type="datetime-local" /></label>
          <label className="field">Формат консультации<select defaultValue={editing?.format ?? "online"} name="format"><option value="online">Онлайн</option><option value="offline">Очно</option></select></label>
          <button className="button field--wide" type="submit">{editing ? "Сохранить изменения" : "Сохранить интервал"}</button>
        </form>
      )}
      {loading && <p>Загружаем интервалы…</p>}
      {!loading && slots.map((slot) => (
        <article className="schedule-row" key={slot.id}>
          <div>
            <h3>{formatSlot(slot.starts_at)} — {formatSlot(slot.ends_at)}</h3>
            <p>{slot.format === "online" ? "Онлайн" : "Очно"} · {slot.status === "available" ? "Доступно" : slot.status === "held" ? "Временно удерживается" : "Подтверждено"}</p>
          </div>
          {slot.status === "available" && <button className="button button--secondary" onClick={() => { setEditingId(slot.id); setFormOpen(true); }} type="button">Изменить</button>}
        </article>
      ))}
    </section>
  );
}
