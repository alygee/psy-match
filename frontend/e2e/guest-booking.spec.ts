import { expect, test } from "@playwright/test";

const CLIENT_EMAIL = "maria.client@example.org";

test("guest requests a slot without registration and sees request status", async ({ page }) => {
  const visitedUrls: string[] = [];
  page.on("framenavigated", (frame) => visitedUrls.push(frame.url()));
  const postBody = page.waitForRequest(
    (request) => request.url().endsWith("/api/v1/booking-requests") && request.method() === "POST",
  );

  await page.goto("/psychologists/anna-smirnova");
  await page.getByRole("link", { name: /Записаться на .*1 января/ }).click();
  await expect(page.getByRole("heading", { name: "Запрос консультации" })).toBeVisible();
  await expect(page.locator("textarea")).toHaveCount(0);

  await page.getByLabel("Как к вам обращаться").fill("Мария");
  await page.getByLabel("E-mail", { exact: true }).check();
  await page.getByRole("textbox", { name: "E-mail" }).fill(CLIENT_EMAIL);
  await page.getByRole("button", { name: "Отправить запрос" }).click();

  const sent = (await postBody).postDataJSON();
  expect(Object.keys(sent).sort()).toEqual(["client_name", "contact_type", "contact_value", "format", "slot_id"]);
  expect(sent).toMatchObject({ slot_id: 11, format: "offline", contact_type: "email" });

  await expect(page).toHaveURL(/\/requests\/manage\/mock-manage-token-123$/);
  await expect(page.getByRole("heading", { name: "Запрос отправлен" })).toBeVisible();
  await expect(page.getByText("Это ещё не подтверждённая запись", { exact: false })).toBeVisible();
  for (const url of visitedUrls) {
    expect(url).not.toContain("example.org");
    expect(url).not.toContain("Мария");
  }
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
  await expect(page.locator('meta[name="referrer"]')).toHaveAttribute("content", "no-referrer");
});

test("taken slot shows a safe message and remaining free times", async ({ page }) => {
  await page.goto("/requests/new?psychologist=anna-smirnova&slot=12");
  await page.getByLabel("Как к вам обращаться").fill("Мария");
  await page.getByRole("textbox", { name: "Телефон" }).fill("+7 917 123-45-67");
  await page.getByRole("button", { name: "Отправить запрос" }).click();

  await expect(page.getByText("Это время уже занято", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: /1 января/ }).click();
  await expect(page).toHaveURL(/slot=11/);
  await expect(page.getByRole("heading", { name: "Запрос консультации" })).toBeVisible();
});

test("unavailable slot link explains that the time is gone", async ({ page }) => {
  await page.goto("/requests/new?psychologist=anna-smirnova&slot=999");
  await expect(page.getByRole("heading", { name: "Это время недоступно" })).toBeVisible();
});
