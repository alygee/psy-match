"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { formatLabels, formatSlotTime } from "@/features/catalog/format";
import type { PublicSlot } from "@/features/catalog/types";
import { apiRequest } from "@/lib/api";

import type { BookingRequestStatus } from "./types";

type Props = { token: string; request: BookingRequestStatus; freeSlots: PublicSlot[] };

type Action = "confirm" | "cancel" | "reschedule" | "decline-reschedule";

const ACTIVE = ["awaiting_psychologist", "awaiting_client", "confirmed", "reschedule_requested"];

export function ManageActions({ token, request, freeSlots }: Props) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [askCancel, setAskCancel] = useState(false);
  const [choosing, setChoosing] = useState(false);

  async function run(action: Action, body?: object) {
    setPending(true);
    setError("");
    try {
      await apiRequest(`/booking-requests/manage/${encodeURIComponent(token)}/${action}`, {
        method: "POST",
        headers: body ? { "Content-Type": "application/json" } : undefined,
        body: body ? JSON.stringify(body) : undefined,
      });
      setAskCancel(false);
      setChoosing(false);
      router.refresh();
    } catch {
      setError("Действие не выполнено: срок истёк, время занято или запись уже изменилась. Обновите страницу.");
    }
    setPending(false);
  }

  const proposalFromPsychologist =
    request.status === "reschedule_requested" && request.reschedule_initiator === "psychologist";
  const sameFormat = freeSlots.filter((slot) => slot.format === request.format);

  return (
    <div className="manage-actions">
      {request.status === "awaiting_client" && (
        <button className="button" disabled={pending} onClick={() => run("confirm")} type="button">
          Подтверждаю запись
        </button>
      )}

      {proposalFromPsychologist && (
        <div className="manage-actions__row">
          <button className="button" disabled={pending} onClick={() => run("confirm")} type="button">
            Подтвердить новое время
          </button>
          <button className="button button--secondary" disabled={pending} onClick={() => run("decline-reschedule")} type="button">
            Оставить прежнее время
          </button>
        </div>
      )}

      {request.status === "confirmed" && (
        <div>
          <button className="button button--secondary" disabled={pending} onClick={() => setChoosing(!choosing)} type="button">
            Перенести
          </button>
          {choosing && (
            sameFormat.length ? (
              <ul className="slot-choices">
                {sameFormat.map((slot) => (
                  <li key={slot.id}>
                    <button className="link-button" disabled={pending} onClick={() => run("reschedule", { slot_id: slot.id })} type="button">
                      {formatSlotTime(slot.starts_at)} · {formatLabels[slot.format]}
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p>Другого свободного времени у специалиста сейчас нет.</p>
            )
          )}
        </div>
      )}

      {ACTIVE.includes(request.status) && (
        askCancel ? (
          <div className="manage-actions__confirm" role="group" aria-label="Подтверждение отмены">
            <p>Отменить запись? Это действие нельзя отменить, время освободится для других клиентов.</p>
            <div className="manage-actions__row">
              <button className="button button--danger" disabled={pending} onClick={() => run("cancel")} type="button">
                Да, отменить
              </button>
              <button className="button button--secondary" disabled={pending} onClick={() => setAskCancel(false)} type="button">
                Нет
              </button>
            </div>
          </div>
        ) : (
          <button className="link-button link-button--danger" disabled={pending} onClick={() => setAskCancel(true)} type="button">
            Отменить запись
          </button>
        )
      )}
      {error && <p className="form__error" role="alert">{error}</p>}
    </div>
  );
}
