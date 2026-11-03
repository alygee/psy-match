"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { formatLabels, formatSlotTime } from "@/features/catalog/format";
import type { SlotFormat } from "@/features/catalog/types";
import { timeLeft } from "@/features/psychologist-requests/sla";
import { apiRequest } from "@/lib/api";

type RequestStatus =
  | "awaiting_psychologist" | "awaiting_client" | "confirmed" | "reschedule_requested"
  | "declined" | "expired" | "cancelled";

interface BookingSlot { id: number; starts_at: string; ends_at: string; format: SlotFormat }

interface PsychologistRequest {
  id: number;
  status: RequestStatus;
  client_name: string;
  format: SlotFormat;
  slot: BookingSlot;
  alternative_proposed: boolean;
  meeting_url: string | null;
  psychologist_deadline_at: string | null;
  client_deadline_at: string | null;
  pending_slot: BookingSlot | null;
  reschedule_initiator: "client" | "psychologist" | null;
  reschedule_deadline_at: string | null;
}

interface ScheduleSlot extends BookingSlot { status: "available" | "held" | "confirmed" }

const statusLabels: Record<RequestStatus, string> = {
  awaiting_psychologist: "Ждёт вашего ответа",
  awaiting_client: "Ждёт подтверждения клиента",
  confirmed: "Запись подтверждена",
  reschedule_requested: "Перенос записи",
  declined: "Отклонена",
  expired: "Срок истёк",
  cancelled: "Отменена",
};

function deadlineText(request: PsychologistRequest, now: Date): string | null {
  const youRespond =
    request.status === "awaiting_psychologist"
    || (request.status === "reschedule_requested" && request.reschedule_initiator === "client");
  const deadline =
    request.status === "awaiting_psychologist" ? request.psychologist_deadline_at
      : request.status === "awaiting_client" ? request.client_deadline_at
        : request.status === "reschedule_requested" ? request.reschedule_deadline_at
          : null;
  if (!deadline) return null;
  const left = timeLeft(deadline, now);
  const who = youRespond ? "Ответить до" : "Клиент отвечает до";
  return `${who} ${formatSlotTime(deadline)} · ${left ? `осталось ${left}` : "срок истёк"}`;
}

function fetchAll(): Promise<[PsychologistRequest[], ScheduleSlot[]]> {
  return Promise.all([
    apiRequest<PsychologistRequest[]>("/psychologist/booking-requests"),
    apiRequest<ScheduleSlot[]>("/psychologist/slots"),
  ]);
}

type Action = "confirm" | "decline" | "propose-time" | "cancel" | "accept-reschedule" | "decline-reschedule";

const notices: Record<Action, string> = {
  confirm: "Время подтверждено. Администратор свяжется с клиентом.",
  decline: "Заявка отклонена, время снова свободно.",
  "propose-time": "Новое время предложено клиенту.",
  cancel: "Запись отменена, время снова свободно.",
  "accept-reschedule": "Перенос принят, прежнее время освобождено.",
  "decline-reschedule": "Перенос отклонён, запись остаётся на прежнем времени.",
};

// Принятие/отклонение переноса — те же эндпоинты confirm/decline.
const endpoints: Record<Action, string> = {
  confirm: "confirm",
  decline: "decline",
  "propose-time": "propose-time",
  cancel: "cancel",
  "accept-reschedule": "confirm",
  "decline-reschedule": "decline",
};

const CANCELLABLE: RequestStatus[] = ["awaiting_client", "confirmed", "reschedule_requested"];

export default function PsychologistRequestsPage() {
  const [requests, setRequests] = useState<PsychologistRequest[]>([]);
  const [freeSlots, setFreeSlots] = useState<ScheduleSlot[]>([]);
  const [loading, setLoading] = useState(true);
  const [proposingId, setProposingId] = useState<number | null>(null);
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [now, setNow] = useState(() => new Date());

  const apply = useCallback(([items, slots]: [PsychologistRequest[], ScheduleSlot[]]) => {
    setRequests(items);
    setFreeSlots(slots.filter((slot) => slot.status === "available" && new Date(slot.starts_at) > new Date()));
  }, []);

  const load = useCallback(async () => apply(await fetchAll()), [apply]);

  useEffect(() => {
    let active = true;
    fetchAll()
      .then((data) => { if (active) apply(data); })
      .catch(() => { if (active) setError("Не удалось загрузить заявки."); })
      .finally(() => { if (active) setLoading(false); });
    const timer = window.setInterval(() => setNow(new Date()), 30_000);
    return () => { active = false; window.clearInterval(timer); };
  }, [apply]);

  async function saveMeetingLink(id: number, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const meetingUrl = String(new FormData(event.currentTarget).get("meeting_url") ?? "");
    setBusyId(id);
    setError("");
    setNotice("");
    try {
      await apiRequest(`/psychologist/booking-requests/${id}/meeting-link`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ meeting_url: meetingUrl }),
      });
      setNotice("Ссылка на встречу сохранена. Клиент увидит её после подтверждения записи.");
    } catch {
      setError("Ссылка не сохранена: укажите адрес, начинающийся с https://");
    }
    await load().catch(() => undefined);
    setBusyId(null);
  }

  async function act(id: number, action: Action, slotId?: number) {
    setBusyId(id);
    setError("");
    setNotice("");
    try {
      await apiRequest(`/psychologist/booking-requests/${id}/${endpoints[action]}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: slotId ? JSON.stringify({ alternative_slot_id: slotId }) : undefined,
      });
      setNotice(notices[action]);
      setProposingId(null);
      setCancellingId(null);
    } catch {
      setError("Действие не выполнено: заявка уже обработана, срок истёк или время занято.");
    }
    await load().catch(() => undefined);
    setBusyId(null);
  }

  return (
    <main className="workspace">
      <section className="panel">
        <div className="landing__eyebrow">Кабинет психолога</div>
        <h1>Заявки</h1>
        <p className="panel__intro">
          На ответ — 3 рабочих часа в окне 08:00–20:00 по Москве. <Link href="/psychologist/schedule">Моё расписание</Link>
        </p>
        {error && <p className="form__error" role="alert">{error}</p>}
        {notice && <p className="form__success" role="status">{notice}</p>}
        {loading ? <p>Загрузка…</p> : requests.length === 0 ? <p>Заявок пока нет.</p> : (
          <ul className="request-list">
            {requests.map((request) => {
              const deadline = deadlineText(request, now);
              const actionable = request.status === "awaiting_psychologist";
              const canPropose = actionable || request.status === "confirmed";
              const clientAsksMove =
                request.status === "reschedule_requested" && request.reschedule_initiator === "client";
              const busy = busyId === request.id;
              return (
                <li className="request-card" key={request.id}>
                  <h2>{request.client_name}</h2>
                  <p>
                    {formatSlotTime(request.slot.starts_at)} · {formatLabels[request.slot.format]}
                    {request.alternative_proposed ? " · предложено другое время" : ""}
                  </p>
                  <p className="request-card__status" data-status={request.status}>{statusLabels[request.status]}</p>
                  {request.pending_slot && (
                    <p className="booking-notice">
                      {clientAsksMove ? "Клиент просит перенести на " : "Вы предложили перенести на "}
                      {formatSlotTime(request.pending_slot.starts_at)}
                    </p>
                  )}
                  {deadline && <p className="request-card__deadline">{deadline}</p>}
                  {clientAsksMove && (
                    <div className="request-card__actions">
                      <button className="button" disabled={busy} onClick={() => act(request.id, "accept-reschedule")} type="button">
                        Принять перенос
                      </button>
                      <button className="button button--secondary" disabled={busy} onClick={() => act(request.id, "decline-reschedule")} type="button">
                        Отклонить перенос
                      </button>
                    </div>
                  )}
                  {request.status === "confirmed" && (
                    <div className="request-card__actions">
                      <button className="button button--secondary" disabled={busy} onClick={() => setProposingId(proposingId === request.id ? null : request.id)} type="button">
                        Перенести
                      </button>
                    </div>
                  )}
                  {actionable && (
                    <div className="request-card__actions">
                      <button className="button" disabled={busyId === request.id} onClick={() => act(request.id, "confirm")} type="button">
                        Подтвердить время
                      </button>
                      <button className="button button--secondary" disabled={busyId === request.id} onClick={() => setProposingId(proposingId === request.id ? null : request.id)} type="button">
                        Предложить другое время
                      </button>
                      <button className="button button--secondary" disabled={busyId === request.id} onClick={() => act(request.id, "decline")} type="button">
                        Отклонить
                      </button>
                    </div>
                  )}
                  {request.format === "online" && ["awaiting_psychologist", "awaiting_client", "confirmed", "reschedule_requested"].includes(request.status) && (
                    <form className="meeting-link" onSubmit={(event) => saveMeetingLink(request.id, event)}>
                      <label className="field">
                        Ссылка на видеовстречу
                        <input defaultValue={request.meeting_url ?? ""} name="meeting_url" placeholder="https://" required type="url" />
                      </label>
                      <button className="button button--secondary" disabled={busyId === request.id} type="submit">Сохранить ссылку</button>
                    </form>
                  )}
                  {canPropose && proposingId === request.id && (
                    <div className="request-card__proposal">
                      {freeSlots.length === 0 ? (
                        <p>Нет свободных интервалов. <Link href="/psychologist/schedule">Добавьте время в расписании</Link>.</p>
                      ) : (
                        <ul className="slot-choices">
                          {freeSlots.map((slot) => (
                            <li key={slot.id}>
                              <button className="link-button" disabled={busyId === request.id} onClick={() => act(request.id, "propose-time", slot.id)} type="button">
                                {formatSlotTime(slot.starts_at)} · {formatLabels[slot.format]}
                              </button>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                  {CANCELLABLE.includes(request.status) && (
                    cancellingId === request.id ? (
                      <div className="manage-actions__confirm" role="group" aria-label="Подтверждение отмены">
                        <p>Отменить запись? Действие необратимо; администратор получит уведомление.</p>
                        <div className="manage-actions__row">
                          <button className="button button--danger" disabled={busy} onClick={() => act(request.id, "cancel")} type="button">
                            Да, отменить
                          </button>
                          <button className="button button--secondary" disabled={busy} onClick={() => setCancellingId(null)} type="button">
                            Нет
                          </button>
                        </div>
                      </div>
                    ) : (
                      <button className="link-button link-button--danger request-card__cancel" disabled={busy} onClick={() => setCancellingId(request.id)} type="button">
                        Отменить запись
                      </button>
                    )
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </main>
  );
}
