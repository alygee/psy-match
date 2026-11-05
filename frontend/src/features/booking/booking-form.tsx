"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { formatLabels, formatSlotTime } from "@/features/catalog/format";
import type { PublicSlot } from "@/features/catalog/types";
import { ApiError, apiRequest } from "@/lib/api";

import type { BookingConflict, BookingCreated } from "./types";

type Props = { slot: PublicSlot; psychologistSlug: string };

export function BookingForm({ slot, psychologistSlug }: Props) {
  const router = useRouter();
  const [contactType, setContactType] = useState<"phone" | "email">("phone");
  const [error, setError] = useState<string | null>(null);
  const [alternatives, setAlternatives] = useState<PublicSlot[] | null>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    try {
      const created = await apiRequest<BookingCreated>("/booking-requests", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          slot_id: slot.id,
          format: slot.format,
          client_name: String(form.get("client_name") ?? ""),
          contact_type: contactType,
          contact_value: String(form.get("contact_value") ?? ""),
          personal_data_consent: form.get("personal_data_consent") === "on",
        }),
      });
      // В URL попадает только непрозрачный токен, без имени и контакта.
      router.replace(`/requests/manage/${created.manage_token}`);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) {
        setError(caught.message);
        setAlternatives((caught.body as BookingConflict).detail.available_slots);
      } else if (caught instanceof ApiError && caught.status === 422) {
        setError(contactType === "phone" ? "Проверьте номер телефона." : "Проверьте адрес e-mail.");
      } else {
        setError("Не удалось отправить запрос. Попробуйте ещё раз.");
      }
      setPending(false);
    }
  }

  if (alternatives) {
    return (
      <div className="booking-conflict" role="alert">
        <p className="form__error">{error}</p>
        {alternatives.length ? (
          <ul className="slot-choices">
            {alternatives.map((alt) => (
              <li key={alt.id}>
                <Link href={`/requests/new?psychologist=${psychologistSlug}&slot=${alt.id}`}>
                  {formatSlotTime(alt.starts_at)} · {formatLabels[alt.format]}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p>Свободного времени у специалиста сейчас нет.</p>
        )}
      </div>
    );
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        Как к вам обращаться
        <input name="client_name" required maxLength={120} autoComplete="given-name" />
      </label>
      <fieldset className="segmented segmented--field">
        <legend>Как с вами связаться</legend>
        <label>
          <input type="radio" name="contact_type" checked={contactType === "phone"} onChange={() => setContactType("phone")} />
          <span>Телефон</span>
        </label>
        <label>
          <input type="radio" name="contact_type" checked={contactType === "email"} onChange={() => setContactType("email")} />
          <span>E-mail</span>
        </label>
      </fieldset>
      <label className="field">
        {contactType === "phone" ? "Телефон" : "E-mail"}
        <input
          key={contactType}
          name="contact_value"
          required
          type={contactType === "phone" ? "tel" : "email"}
          autoComplete={contactType === "phone" ? "tel" : "email"}
          placeholder={contactType === "phone" ? "+7 900 000-00-00" : "name@example.ru"}
        />
      </label>
      <label className="consent">
        <input type="checkbox" name="personal_data_consent" required />
        <span>
          Даю согласие на обработку моих персональных данных (имя и контакт) для записи на консультацию
          в соответствии с{" "}
          <Link href="/privacy" target="_blank" rel="noopener">
            политикой обработки персональных данных
          </Link>
        </span>
      </label>
      {error ? <p className="form__error" role="alert">{error}</p> : null}
      <button className="button" type="submit" disabled={pending}>
        {pending ? "Отправляем…" : "Отправить запрос"}
      </button>
    </form>
  );
}
