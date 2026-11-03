import type { PublicSlot, SlotFormat } from "@/features/catalog/types";

export type BookingStatus =
  | "awaiting_psychologist"
  | "awaiting_client"
  | "confirmed"
  | "reschedule_requested"
  | "declined"
  | "expired"
  | "cancelled";

export type BookingCreated = { request_id: number; status: BookingStatus; manage_token: string };

export type BookingConflict = { detail: { message: string; available_slots: PublicSlot[] } };

export type BookingRequestStatus = {
  status: BookingStatus;
  psychologist_name: string;
  psychologist_slug: string;
  format: SlotFormat;
  starts_at: string;
  ends_at: string;
  psychologist_deadline_at: string | null;
  client_deadline_at: string | null;
  alternative_proposed: boolean;
  exact_address: string | null;
  meeting_url: string | null;
  pending_slot: PublicSlot | null;
  reschedule_initiator: "client" | "psychologist" | null;
  reschedule_deadline_at: string | null;
};

export const statusText: Record<BookingStatus, { title: string; text: string }> = {
  awaiting_psychologist: {
    title: "Запрос отправлен",
    text: "Это ещё не подтверждённая запись. Психолог ответит в течение трёх рабочих часов (08:00–20:00 по Москве), после чего администратор свяжется с вами по указанному контакту.",
  },
  awaiting_client: {
    title: "Подтвердите время",
    text: "Психолог готов провести консультацию в указанное время. Подтвердите запись, пока не истёк срок, — иначе время освободится.",
  },
  confirmed: {
    title: "Запись подтверждена",
    text: "Консультация подтверждена психологом и вами. Оплата — напрямую психологу.",
  },
  reschedule_requested: {
    title: "Перенос записи",
    text: "Прежнее время остаётся за вами, пока новое не подтверждено.",
  },
  declined: { title: "Запрос закрыт", text: "Время не подошло. Вы можете выбрать другое свободное время." },
  expired: { title: "Срок ответа истёк", text: "Запрос закрыт, время освобождено. Выберите другое свободное время." },
  cancelled: { title: "Запрос отменён", text: "Время освобождено." },
};
