import { expect, test, type Page } from "@playwright/test";

test("client cancels a confirmed booking after an explicit confirmation", async ({ page }) => {
  await page.goto("/requests/manage/mock-booked-cancel");
  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();

  await page.getByRole("button", { name: "Отменить запись" }).click();
  await expect(page.getByText("Это действие нельзя отменить", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Нет" }).click();
  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();

  await page.getByRole("button", { name: "Отменить запись" }).click();
  await page.getByRole("button", { name: "Да, отменить" }).click();

  await expect(page.getByRole("heading", { name: "Запрос отменён" })).toBeVisible();
  await expect(page.getByText("telemost.example")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Отменить запись" })).toHaveCount(0);
});

test("client asks to move a booking; original time stays until the psychologist answers", async ({ page }) => {
  await page.goto("/requests/manage/mock-booked-move");
  await page.getByRole("button", { name: "Перенести" }).click();
  // Предлагается только время того же формата (очно).
  await expect(page.getByRole("button", { name: /Онлайн/ })).toHaveCount(0);
  await page.getByRole("button", { name: /01\.01\.2030.*Очно/ }).click();

  await expect(page.getByRole("heading", { name: "Перенос записи" })).toBeVisible();
  await expect(page.getByText("Вы попросили перенести на", { exact: false })).toBeVisible();
  await expect(page.getByText("Текущее время")).toBeVisible();
  await expect(page.getByText(/05\.01\.2030/)).toBeVisible();
});

async function openPsychologistProposal(page: Page, token: string) {
  await page.goto(`/requests/manage/${token}`);
  await expect(page.getByText("Психолог предлагает перенести на", { exact: false })).toBeVisible();
}

test("client accepts the psychologist's reschedule", async ({ page }) => {
  await openPsychologistProposal(page, "mock-psy-move");

  await page.getByRole("button", { name: "Подтвердить новое время" }).click();

  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();
  await expect(page.getByText(/09\.01\.2030/)).toBeVisible();
});

test("client keeps the original time", async ({ page }) => {
  await openPsychologistProposal(page, "mock-psy-move-keep");

  await page.getByRole("button", { name: "Оставить прежнее время" }).click();

  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();
  await expect(page.getByText(/10\.01\.2030/)).toHaveCount(0);
});
