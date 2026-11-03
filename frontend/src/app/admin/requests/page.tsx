"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { formatLabels, formatSlotTime } from "@/features/catalog/format";
import type { SlotFormat } from "@/features/catalog/types";
import { ApiError, apiRequest } from "@/lib/api";

type RequestStatus =
  | "awaiting_psychologist" | "awaiting_client" | "confirmed" | "reschedule_requested"
  | "declined" | "expired" | "cancelled";

interface BookingSlot { id: number; starts_at: string; ends_at: string; format: SlotFormat }

interface AdminRequest {
  id: number;
  status: RequestStatus;
  client_name: string;
  contact_type: "phone" | "email";
  contact_value: string;
  psychologist_name: string;
  format: SlotFormat;
  slot: BookingSlot;
  pending_slot: BookingSlot | null;
  reschedule_initiator: "client" | "psychologist" | null;
  psychologist_deadline_at: string | null;
  client_deadline_at: string | null;
  reschedule_deadline_at: string | null;
  notification_failed: boolean;
}

const statusLabels: Record<RequestStatus, string> = {
  awaiting_psychologist: "Ждёт ответа психолога",
  awaiting_client: "Ждёт подтверждения клиента",
  confirmed: "Запись подтверждена",
  reschedule_requested: "Перенос",
  declined: "Отклонена",
  expired: "Срок истёк",
  cancelled: "Отменена",
};

const ACTIVE: RequestStatus[] = ["awaiting_psychologist", "awaiting_client", "confirmed", "reschedule_requested"];

function deadlineOf(request: AdminRequest): string | null {
  if (request.status === "awaiting_psychologist") return request.psychologist_deadline_at;
  if (request.status === "awaiting_client") return request.client_deadline_at;
  if (request.status === "reschedule_requested") return request.reschedule_deadline_at;
  return null;
}

function fetchRequests(status: string): Promise<AdminRequest[]> {
  return apiRequest<AdminRequest[]>(`/admin/booking-requests${status ? `?status=${status}` : ""}`);
}

export default function AdminRequestsPage() {
  const [status, setStatus] = useState("");
  const [requests, setRequests] = useState<AdminRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    fetchRequests(status)
      .then((items) => { if (active) setRequests(items); })
      .catch(() => { if (active) setError("Не удалось загрузить заявки."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [status]);

  const reload = useCallback(async () => setRequests(await fetchRequests(status)), [status]);

  async function cancel(id: number) {
    setError("");
    setNotice("");
    try {
      await apiRequest(`/admin/booking-requests/${id}/cancel`, { method: "POST" });
      setNotice("Запись отменена, время освобождено.");
    } catch {
      setError("Не удалось отменить: запись уже изменилась.");
    }
    setCancellingId(null);
    await reload().catch(() => undefined);
  }

  async function sendTest() {
    setError("");
    setNotice("");
    try {
      await apiRequest("/admin/notifications/test", { method: "POST" });
      setNotice("Тестовое уведомление отправлено в Telegram.");
    } catch (caught) {
      setError(
        caught instanceof ApiError && caught.status === 503
          ? "Telegram не настроен: задайте TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID."
          : "Telegram не принял тестовое уведомление.",
      );
    }
  }

  return (
    <main className="workspace">
      <section className="panel">
        <div className="landing__eyebrow">Кабинет администратора</div>
        <h1>Заявки</h1>
        <p className="panel__intro">
          Свяжитесь с клиентом по указанному контакту после ответа психолога. <Link href="/admin/psychologists">Психологи</Link>
        </p>
        <div className="admin-toolbar">
          <label className="field">
            Статус
            <select value={status} onChange={(event) => { setLoading(true); setStatus(event.target.value); }}>
              <option value="">Все</option>
              {Object.entries(statusLabels).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <button className="button button--secondary" onClick={sendTest} type="button">
            Проверить Telegram
          </button>
        </div>
        {error && <p className="form__error" role="alert">{error}</p>}
        {notice && <p className="form__success" role="status">{notice}</p>}
        {loading ? <p>Загрузка…</p> : requests.length === 0 ? <p>Заявок нет.</p> : (
          <ul className="request-list">
            {requests.map((request) => {
              const deadline = deadlineOf(request);
              return (
                <li className="request-card" key={request.id}>
                  <h2>{request.client_name}</h2>
                  <p>
                    {request.contact_type === "phone" ? "Телефон" : "E-mail"}: {request.contact_value}
                  </p>
                  <p>
                    {request.psychologist_name} · {formatSlotTime(request.slot.starts_at)} · {formatLabels[request.slot.format]}
                  </p>
                  {request.pending_slot && (
                    <p className="booking-notice">
                      {request.reschedule_initiator === "client" ? "Клиент просит перенести" : "Психолог предлагает перенести"} на {formatSlotTime(request.pending_slot.starts_at)}
                    </p>
                  )}
                  <p className="request-card__status" data-status={request.status}>{statusLabels[request.status]}</p>
                  {deadline && <p className="request-card__deadline">Срок ответа: {formatSlotTime(deadline)}</p>}
                  {request.notification_failed && (
                    <p className="delivery-failed" role="status">Уведомление в Telegram не доставлено — проверьте настройки бота.</p>
                  )}
                  {ACTIVE.includes(request.status) && (
                    cancellingId === request.id ? (
                      <div className="manage-actions__confirm" role="group" aria-label="Подтверждение отмены">
                        <p>Отменить запись? Действие необратимо.</p>
                        <div className="manage-actions__row">
                          <button className="button button--danger" onClick={() => cancel(request.id)} type="button">Да, отменить</button>
                          <button className="button button--secondary" onClick={() => setCancellingId(null)} type="button">Нет</button>
                        </div>
                      </div>
                    ) : (
                      <button className="link-button link-button--danger request-card__cancel" onClick={() => setCancellingId(request.id)} type="button">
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
