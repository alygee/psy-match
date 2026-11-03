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
const slots = [{ id: 11, starts_at: "2030-01-01T07:00:00Z", ends_at: "2030-01-01T08:00:00Z", format: "offline" }];

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

createServer((req, res) => {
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
  return send(res, 404, { detail: "Not found" });
}).listen(port, "127.0.0.1");
