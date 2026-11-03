import { expect, test } from "@playwright/test";

const request = {
  id: 9,
  status: "confirmed",
  client_name: "Мария",
  contact_type: "phone",
  contact_value: "+79171234567",
  psychologist_name: "Анна Смирнова",
  format: "online",
  slot: { id: 1, starts_at: "2030-01-01T07:00:00Z", ends_at: "2030-01-01T08:00:00Z", format: "online" },
  pending_slot: null,
  reschedule_initiator: null,
  psychologist_deadline_at: null,
  client_deadline_at: null,
  reschedule_deadline_at: null,
  notification_failed: true,
};

test("admin sees requests with contacts, delivery failures, filters and cancels", async ({ page }) => {
  let current = { ...request };
  const listUrls: string[] = [];
  await page.route("**/api/v1/admin/booking-requests**", async (route) => {
    const url = route.request().url();
    if (url.endsWith("/9/cancel")) {
      current = { ...current, status: "cancelled" };
      await route.fulfill({ json: current });
      return;
    }
    listUrls.push(url);
    const status = new URL(url).searchParams.get("status");
    await route.fulfill({ json: !status || status === current.status ? [current] : [] });
  });
  await page.goto("/admin/requests");

  await expect(page.getByRole("heading", { name: "Мария" })).toBeVisible();
  await expect(page.getByText("Телефон: +79171234567")).toBeVisible();
  await expect(page.getByText("Уведомление в Telegram не доставлено", { exact: false })).toBeVisible();

  await page.getByLabel("Статус").selectOption("expired");
  await expect(page.getByText("Заявок нет.")).toBeVisible();
  expect(listUrls.at(-1)).toContain("status=expired");
  await page.getByLabel("Статус").selectOption("");

  await page.getByRole("button", { name: "Отменить запись" }).click();
  await page.getByRole("button", { name: "Да, отменить" }).click();
  await expect(page.getByText("Запись отменена", { exact: false })).toBeVisible();
  await expect(page.locator(".request-card__status")).toHaveText("Отменена");
});

test("admin checks Telegram configuration", async ({ page }) => {
  await page.route("**/api/v1/admin/booking-requests**", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/v1/admin/notifications/test", (route) =>
    route.fulfill({ status: 503, json: { detail: "Telegram is not configured" } }),
  );
  await page.goto("/admin/requests");

  await page.getByRole("button", { name: "Проверить Telegram" }).click();

  await expect(page.getByText("Telegram не настроен", { exact: false })).toBeVisible();
});
