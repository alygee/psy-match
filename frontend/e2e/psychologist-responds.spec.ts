import { expect, test, type Page } from "@playwright/test";

const deadline = new Date(Date.now() + 2 * 60 * 60 * 1000 + 5 * 60 * 1000).toISOString();

const baseRequest = {
  id: 7,
  status: "awaiting_psychologist",
  client_name: "Мария",
  format: "online",
  slot: { id: 1, starts_at: "2030-01-01T07:00:00Z", ends_at: "2030-01-01T08:00:00Z", format: "online" },
  alternative_proposed: false,
  psychologist_deadline_at: deadline,
  client_deadline_at: null,
};

const freeSlot = {
  id: 2,
  psychologist_id: 3,
  starts_at: "2030-01-02T09:00:00Z",
  ends_at: "2030-01-02T10:00:00Z",
  format: "online",
  status: "available",
  version: 1,
};

async function mockApi(page: Page) {
  let current: Record<string, unknown> = { ...baseRequest };
  const calls: { action: string; body: unknown }[] = [];
  await page.route("**/api/v1/psychologist/slots", (route) =>
    route.fulfill({ json: [{ ...baseRequest.slot, psychologist_id: 3, status: "held", version: 2 }, freeSlot] }),
  );
  await page.route("**/api/v1/psychologist/booking-requests", (route) => route.fulfill({ json: [current] }));
  await page.route("**/api/v1/psychologist/booking-requests/7/*", async (route) => {
    const action = route.request().url().split("/").pop() ?? "";
    calls.push({ action, body: route.request().postDataJSON() });
    if (action === "confirm") current = { ...current, status: "awaiting_client", client_deadline_at: deadline };
    if (action === "decline") current = { ...current, status: "declined" };
    if (action === "propose-time") {
      current = { ...current, status: "awaiting_client", alternative_proposed: true, slot: { ...freeSlot }, client_deadline_at: deadline };
    }
    await route.fulfill({ json: current });
  });
  return calls;
}

test("psychologist sees SLA countdown and confirms a request", async ({ page }) => {
  const calls = await mockApi(page);
  await page.goto("/psychologist/requests");

  await expect(page.getByRole("heading", { name: "Мария" })).toBeVisible();
  await expect(page.getByText("Ждёт вашего ответа")).toBeVisible();
  await expect(page.getByText(/Ответить до .* осталось 2 ч [45] мин/)).toBeVisible();

  await page.getByRole("button", { name: "Подтвердить время" }).click();
  await expect(page.getByText("Время подтверждено", { exact: false })).toBeVisible();
  await expect(page.getByText("Ждёт подтверждения клиента")).toBeVisible();
  await expect(page.getByRole("button", { name: "Подтвердить время" })).toHaveCount(0);
  expect(calls.map((call) => call.action)).toEqual(["confirm"]);
});

test("psychologist proposes another free time", async ({ page }) => {
  const calls = await mockApi(page);
  await page.goto("/psychologist/requests");

  await page.getByRole("button", { name: "Предложить другое время" }).click();
  await page.getByRole("button", { name: /02\.01\.2030/ }).click();

  await expect(page.getByText("Новое время предложено клиенту.")).toBeVisible();
  await expect(page.getByText("предложено другое время", { exact: false })).toBeVisible();
  expect(calls).toEqual([{ action: "propose-time", body: { alternative_slot_id: 2 } }]);
});

test("psychologist declines a request", async ({ page }) => {
  await mockApi(page);
  await page.goto("/psychologist/requests");

  await page.getByRole("button", { name: "Отклонить" }).click();

  await expect(page.getByText("Заявка отклонена", { exact: false })).toBeVisible();
  await expect(page.getByText("Отклонена", { exact: true })).toBeVisible();
});

test("psychologist adds a meeting link for an online request", async ({ page }) => {
  await mockApi(page);
  let saved: unknown;
  await page.route("**/api/v1/psychologist/booking-requests/7/meeting-link", async (route) => {
    saved = route.request().postDataJSON();
    await route.fulfill({ json: { ...baseRequest, meeting_url: (saved as { meeting_url: string }).meeting_url } });
  });
  await page.goto("/psychologist/requests");

  await page.getByLabel("Ссылка на видеовстречу").fill("https://telemost.example/j/123");
  await page.getByRole("button", { name: "Сохранить ссылку" }).click();

  await expect(page.getByText("Ссылка на встречу сохранена", { exact: false })).toBeVisible();
  expect(saved).toEqual({ meeting_url: "https://telemost.example/j/123" });
});

test("psychologist accepts a client's reschedule request and can cancel with confirmation", async ({ page }) => {
  let current: Record<string, unknown> = {
    ...baseRequest,
    status: "reschedule_requested",
    pending_slot: { id: 2, starts_at: "2030-01-02T09:00:00Z", ends_at: "2030-01-02T10:00:00Z", format: "online" },
    reschedule_initiator: "client",
    reschedule_deadline_at: deadline,
  };
  const calls: string[] = [];
  await page.route("**/api/v1/psychologist/slots", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/v1/psychologist/booking-requests", (route) => route.fulfill({ json: [current] }));
  await page.route("**/api/v1/psychologist/booking-requests/7/*", async (route) => {
    const action = route.request().url().split("/").pop() ?? "";
    calls.push(action);
    if (action === "confirm") {
      current = { ...current, status: "confirmed", slot: current.pending_slot, pending_slot: null, reschedule_initiator: null };
    }
    if (action === "cancel") current = { ...current, status: "cancelled" };
    await route.fulfill({ json: current });
  });
  await page.goto("/psychologist/requests");

  await expect(page.getByText("Клиент просит перенести на", { exact: false })).toBeVisible();
  await expect(page.getByText(/Ответить до .* осталось/)).toBeVisible();
  await page.getByRole("button", { name: "Принять перенос" }).click();
  await expect(page.getByText("Перенос принят", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Перенести" })).toBeVisible();

  await page.getByRole("button", { name: "Отменить запись" }).click();
  await page.getByRole("button", { name: "Да, отменить" }).click();
  await expect(page.getByText("Запись отменена", { exact: false })).toBeVisible();
  expect(calls).toEqual(["confirm", "cancel"]);
});
