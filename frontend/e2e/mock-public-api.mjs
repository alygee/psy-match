// Мок публичного API для SSR-страниц в e2e. Точный адрес намеренно не отдаётся,
// как и в настоящем API; тест проверяет, что его нет в HTML/sitemap/metadata.
import { createServer } from "node:http";

const port = Number(process.env.MOCK_API_PORT ?? 8100);
const anna = {
  slug: "anna-smirnova",
  display_name: "Анна Смирнова",
  bio: "Работаю с тревогой и выгоранием.",
  price_rub: 3500,
  formats: ["online", "offline"],
  neighborhood: "Центр, м. Кремлёвская",
  next_available_at: "2030-01-01T07:00:00Z",
};
const ivan = {
  slug: "ivan-petrov",
  display_name: "Иван Петров",
  bio: "Семейная терапия.",
  price_rub: 4000,
  formats: ["online"],
  neighborhood: "Ново-Савиновский район",
  next_available_at: "2030-01-03T09:00:00Z",
};
const slots = [
  { id: 11, starts_at: "2030-01-01T07:00:00Z", ends_at: "2030-01-01T08:00:00Z", format: "offline" },
  { id: 12, starts_at: "2030-01-02T07:00:00Z", ends_at: "2030-01-02T08:00:00Z", format: "online" },
];
const MANAGE_TOKEN = "mock-manage-token-123";

// Состояния заявок по токену. Адрес и ссылка отдаются только в статусе confirmed — как в настоящем API.
const requestStates = {
  [MANAGE_TOKEN]: { status: "awaiting_psychologist", format: "offline", slot: slots[0] },
  "mock-confirm-online": {
    status: "awaiting_client", format: "online", slot: slots[1], alternative: true,
    meetingUrl: "https://telemost.example/j/123",
  },
  "mock-confirm-offline": { status: "awaiting_client", format: "offline", slot: slots[0], address: "ул. Баумана, 1" },
  "mock-confirm-late": { status: "awaiting_client", format: "online", slot: slots[1], late: true },
  "mock-booked-cancel": {
    status: "confirmed", format: "online", slot: slots[1], meetingUrl: "https://telemost.example/j/1",
  },
  "mock-booked-move": { status: "confirmed", format: "offline", slot: { ...slots[0], starts_at: "2030-01-05T07:00:00Z" } },
  "mock-psy-move": {
    status: "reschedule_requested", format: "online", slot: slots[1],
    pending: { id: 21, starts_at: "2030-01-09T07:00:00Z", ends_at: "2030-01-09T08:00:00Z", format: "online" },
    initiator: "psychologist",
  },
  "mock-psy-move-keep": {
    status: "reschedule_requested", format: "online", slot: slots[1],
    pending: { id: 22, starts_at: "2030-01-10T07:00:00Z", ends_at: "2030-01-10T08:00:00Z", format: "online" },
    initiator: "psychologist",
  },
};

function view(state) {
  const confirmed = state.status === "confirmed" || state.status === "reschedule_requested";
  return {
    status: state.status,
    psychologist_name: anna.display_name,
    psychologist_slug: anna.slug,
    format: state.format,
    starts_at: state.slot.starts_at,
    ends_at: state.slot.ends_at,
    psychologist_deadline_at: "2030-01-01T10:00:00Z",
    client_deadline_at: state.status === "awaiting_client" ? "2030-01-01T13:00:00Z" : null,
    alternative_proposed: Boolean(state.alternative),
    exact_address: confirmed ? (state.address ?? null) : null,
    meeting_url: confirmed ? (state.meetingUrl ?? null) : null,
    pending_slot: state.pending ?? null,
    reschedule_initiator: state.initiator ?? null,
    reschedule_deadline_at: state.pending ? "2030-01-01T13:00:00Z" : null,
  };
}

async function readJson(req) {
  let raw = "";
  for await (const chunk of req) raw += chunk;
  return JSON.parse(raw || "{}");
}

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

createServer(async (req, res) => {
  const url = new URL(req.url, `http://127.0.0.1:${port}`);
  if (url.pathname === "/api/v1/health") return send(res, 200, { status: "ok" });
  if (url.pathname === "/api/v1/public/psychologists") {
    let items = [anna, ivan];
    const format = url.searchParams.get("format");
    if (format) items = items.filter((p) => p.formats.includes(format));
    const from = url.searchParams.get("from");
    const to = url.searchParams.get("to");
    if (from && to) items = items.filter((p) => p.next_available_at >= from && p.next_available_at < to);
    return send(res, 200, items);
  }
  if (url.pathname === "/api/v1/public/psychologists/anna-smirnova") return send(res, 200, { ...anna, slots });
  if (url.pathname === "/api/v1/booking-requests" && req.method === "POST") {
    const body = await readJson(req);
    const allowed = ["slot_id", "format", "client_name", "contact_type", "contact_value", "personal_data_consent"];
    if (body.personal_data_consent !== true) return send(res, 422, { detail: "consent required" });
    if (Object.keys(body).some((key) => !allowed.includes(key))) return send(res, 422, { detail: "extra field" });
    // Слот 12 в моке «уже занят» другим клиентом.
    if (body.slot_id === 12) {
      return send(res, 409, {
        detail: { message: "Это время уже занято. Выберите другое свободное время.", available_slots: [slots[0]] },
      });
    }
    return send(res, 201, { request_id: 1, status: "awaiting_psychologist", manage_token: MANAGE_TOKEN });
  }
  const manage = url.pathname.match(/^\/api\/v1\/booking-requests\/manage\/([^/]+)(?:\/([a-z-]+))?$/);
  if (manage) {
    const [, token, action] = manage;
    const state = requestStates[token];
    if (!state) return send(res, 404, { detail: "Request not found" });
    const conflict = () => send(res, 409, { detail: "Conflict" });
    if (action && req.method === "POST") {
      if (action === "confirm") {
        if (state.status === "reschedule_requested" && state.initiator === "psychologist") {
          Object.assign(state, { status: "confirmed", slot: state.pending, pending: undefined, initiator: undefined });
        } else if (state.status === "awaiting_client" && !state.late) {
          state.status = "confirmed";
        } else return conflict();
      } else if (action === "cancel") {
        if (["cancelled", "declined", "expired"].includes(state.status)) return conflict();
        Object.assign(state, { status: "cancelled", pending: undefined, initiator: undefined });
      } else if (action === "reschedule") {
        const body = await readJson(req);
        const target = slots.find((slot) => slot.id === body.slot_id);
        if (state.status !== "confirmed" || !target) return conflict();
        Object.assign(state, { status: "reschedule_requested", pending: target, initiator: "client" });
      } else if (action === "decline-reschedule") {
        if (state.status !== "reschedule_requested") return conflict();
        Object.assign(state, { status: "confirmed", pending: undefined, initiator: undefined });
      }
    }
    return send(res, 200, view(state));
  }
  return send(res, 404, { detail: "Not found" });
}).listen(port, "127.0.0.1");
