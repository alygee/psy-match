import { expect, test } from "@playwright/test";

const CLIENT_EMAIL = "maria.client@example.org";

test("guest requests a slot without registration and sees request status", async ({ page }) => {
  const visitedUrls: string[] = [];
  page.on("framenavigated", (frame) => visitedUrls.push(frame.url()));
  const postBody = page.waitForRequest(
    (request) => request.url().endsWith("/api/v1/booking-requests") && request.method() === "POST",
  );

  await page.goto("/psychologists/anna-smirnova");
  await page.getByRole("link", { name: /Записаться на .*01\.01\.2030/ }).click();
  await expect(page.getByRole("heading", { name: "Запрос консультации" })).toBeVisible();
  await expect(page.locator("textarea")).toHaveCount(0);

  await page.getByLabel("Как к вам обращаться").fill("Мария");
  await page.getByLabel("E-mail", { exact: true }).check();
  await page.getByRole("textbox", { name: "E-mail" }).fill(CLIENT_EMAIL);
  await expect(page.getByRole("link", { name: "политикой обработки персональных данных" })).toHaveAttribute("href", "/privacy");
  await page.getByRole("checkbox", { name: /Даю согласие на обработку/ }).check();
  await page.getByRole("button", { name: "Отправить запрос" }).click();

  const sent = (await postBody).postDataJSON();
  expect(Object.keys(sent).sort()).toEqual(["client_name", "contact_type", "contact_value", "format", "personal_data_consent", "slot_id"]);
  expect(sent).toMatchObject({ slot_id: 11, format: "offline", contact_type: "email", personal_data_consent: true });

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
  await page.getByRole("checkbox", { name: /Даю согласие на обработку/ }).check();
  await page.getByRole("button", { name: "Отправить запрос" }).click();

  await expect(page.getByText("Это время уже занято", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: /01\.01\.2030/ }).click();
  await expect(page).toHaveURL(/slot=11/);
  await expect(page.getByRole("heading", { name: "Запрос консультации" })).toBeVisible();
});

test("unavailable slot link explains that the time is gone", async ({ page }) => {
  await page.goto("/requests/new?psychologist=anna-smirnova&slot=999");
  await expect(page.getByRole("heading", { name: "Это время недоступно" })).toBeVisible();
});

test("request is not sent without personal data consent", async ({ page }) => {
  let posted = false;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/v1/booking-requests") && request.method() === "POST") posted = true;
  });
  await page.goto("/requests/new?psychologist=anna-smirnova&slot=11");
  await page.getByLabel("Как к вам обращаться").fill("Мария");
  await page.getByRole("textbox", { name: "Телефон" }).fill("+7 917 123-45-67");
  await page.getByRole("button", { name: "Отправить запрос" }).click();

  const consent = page.getByRole("checkbox", { name: /Даю согласие на обработку/ });
  expect(await consent.evaluate((el: HTMLInputElement) => el.validity.valueMissing)).toBe(true);
  expect(posted).toBe(false);
});

test("privacy policy page is public and linked from the footer", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("contentinfo").getByRole("link", { name: "Политика обработки персональных данных" }).click();
  await expect(page).toHaveURL(/\/privacy$/);
  await expect(page.getByRole("heading", { level: 1, name: "Политика обработки персональных данных" })).toBeVisible();
  await expect(page.getByText("на территории Российской Федерации", { exact: false })).toBeVisible();
});
