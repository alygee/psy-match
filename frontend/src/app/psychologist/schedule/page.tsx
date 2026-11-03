"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

interface ScheduleSlot {
  id: number;
  psychologist_id: number;
  starts_at: string;
  ends_at: string;
  format: "online" | "offline";
  status: "available" | "held" | "confirmed";
  version: number;
}

function asMoscowInput(value: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Moscow",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(value));
  const part = (type: string) => parts.find((item) => item.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}T${part("hour")}:${part("minute")}`;
}

function asUtcIso(value: FormDataEntryValue | null): string {
  if (typeof value !== "string") return "";
  return new Date(`${value}:00+03:00`).toISOString();
}

function displayTime(value: string): string {
  return new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

const statusLabels: Record<ScheduleSlot["status"], string> = {
  available: "Доступно",
  held: "Временно удерживается",
  confirmed: "Подтверждено",
};

export default function PsychologistSchedulePage() {
  const [slots, setSlots] = useState<ScheduleSlot[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    apiRequest<ScheduleSlot[]>("/psychologist/slots")
      .then((items) => {
        if (active) setSlots(items);
      })
      .catch((caughtError: unknown) => {
        if (active) {
          setError(caughtError instanceof Error ? caughtError.message : "Не удалось загрузить расписание.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const editingSlot = slots.find((slot) => slot.id === editingId);

  async function saveSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const payload = {
      starts_at: asUtcIso(form.get("starts_at")),
      ends_at: asUtcIso(form.get("ends_at")),
      format: form.get("format"),
      ...(editingSlot ? { version: editingSlot.version } : {}),
    };
    try {
      if (editingSlot) {
        const updated = await apiRequest<ScheduleSlot>(`/psychologist/slots/${editingSlot.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        setSlots((current) => current.map((slot) => slot.id === updated.id ? updated : slot));
        setNotice("Изменения сохранены");
      } else {
        const created = await apiRequest<ScheduleSlot>("/psychologist/slots", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        setSlots((current) => [...current, created].sort((a, b) => a.starts_at.localeCompare(b.starts_at)));
        setNotice("Интервал добавлен");
      }
      setShowForm(false);
      setEditingId(null);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось сохранить интервал.");
    }
  }

  function beginEdit(slot: ScheduleSlot) {
    setEditingId(slot.id);
    setShowForm(true);
    setError("");
    setNotice("");
  }

  return (
    <main className="workspace">
      <section className="panel">
        <div className="landing__eyebrow">Кабинет психолога</div>
        <h1>Моё расписание</h1>
        <p className="panel__intro">Добавляйте свободные интервалы. Удерживаемые и подтверждённые интервалы нельзя редактировать. <Link href="/psychologist/requests">Заявки</Link></p>
        {error && <p className="form__error" role="alert">{error}</p>}
        {notice && <p className="form__success" role="status">{notice}</p>}
        <button className="button" onClick={() => { setEditingId(null); setShowForm(true); setError(""); }} type="button">
          Добавить интервал
        </button>
        {showForm && (
          <form className="form form--grid slot-form" onSubmit={saveSlot}>
            <label className="field">Начало<input defaultValue={editingSlot ? asMoscowInput(editingSlot.starts_at) : ""} name="starts_at" required type="datetime-local" /></label>
            <label className="field">Окончание<input defaultValue={editingSlot ? asMoscowInput(editingSlot.ends_at) : ""} name="ends_at" required type="datetime-local" /></label>
            <label className="field">Формат консультации
              <select defaultValue={editingSlot?.format ?? "online"} name="format">
                <option value="online">Онлайн</option>
                <option value="offline">Очно</option>
              </select>
            </label>
            {error && <p className="form__error field--wide" role="alert">{error}</p>}
            <button className="button field--wide" type="submit">
              {editingSlot ? "Сохранить изменения" : "Сохранить интервал"}
            </button>
            <button className="button button--secondary field--wide" onClick={() => { setShowForm(false); setEditingId(null); }} type="button">Отмена</button>
          </form>
        )}
        <section className="schedule-list" aria-label="Слоты расписания">
          <h2>Интервалы</h2>
          {loading && <p>Загружаем расписание…</p>}
          {!loading && slots.length === 0 && <p>Свободных интервалов пока нет.</p>}
          {slots.map((slot) => (
            <article className="schedule-row" key={slot.id}>
              <div>
                <h3>{displayTime(slot.starts_at)} — {new Intl.DateTimeFormat("ru-RU", { timeZone: "Europe/Moscow", hour: "2-digit", minute: "2-digit" }).format(new Date(slot.ends_at))}</h3>
                <p>{slot.format === "online" ? "Онлайн" : "Очно"} · {statusLabels[slot.status]}</p>
              </div>
              {slot.status === "available" && (
                <button className="button button--secondary" onClick={() => beginEdit(slot)} type="button" aria-label={`Изменить слот ${slot.id}`}>
                  Изменить
                </button>
              )}
            </article>
          ))}
        </section>
      </section>
    </main>
  );
}
