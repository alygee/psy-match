"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { apiRequest } from "@/lib/api";

export function ConfirmBookingButton({ token }: { token: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function confirm() {
    setPending(true);
    setError("");
    try {
      await apiRequest(`/booking-requests/manage/${encodeURIComponent(token)}/confirm`, { method: "POST" });
      router.refresh();
    } catch {
      setError("Не удалось подтвердить: срок истёк или запись уже изменилась. Обновите страницу.");
      setPending(false);
    }
  }

  return (
    <div className="confirm-booking">
      <button className="button" disabled={pending} onClick={confirm} type="button">
        {pending ? "Подтверждаем…" : "Подтверждаю запись"}
      </button>
      {error && <p className="form__error" role="alert">{error}</p>}
    </div>
  );
}
