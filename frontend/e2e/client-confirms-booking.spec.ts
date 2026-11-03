import { expect, test } from "@playwright/test";

test("client confirms proposed online time and then sees the meeting link", async ({ page, request }) => {
  const before = await (await request.get("/requests/manage/mock-confirm-online")).text();
  expect(before).not.toContain("telemost.example");

  await page.goto("/requests/manage/mock-confirm-online");
  await expect(page.getByRole("heading", { name: "Подтвердите время" })).toBeVisible();
  await expect(page.getByText("Психолог предложил другое время", { exact: false })).toBeVisible();
  await expect(page.getByText(/Подтвердите до/)).toBeVisible();

  await page.getByRole("button", { name: "Подтверждаю запись" }).click();

  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();
  const link = page.getByRole("link", { name: "https://telemost.example/j/123" });
  await expect(link).toHaveAttribute("rel", /noreferrer/);
  await expect(page.getByRole("button", { name: "Подтверждаю запись" })).toHaveCount(0);
});

test("exact address appears only after client confirmation", async ({ page }) => {
  await page.goto("/requests/manage/mock-confirm-offline");
  await expect(page.getByText("Баумана")).toHaveCount(0);

  await page.getByRole("button", { name: "Подтверждаю запись" }).click();

  await expect(page.getByRole("heading", { name: "Запись подтверждена" })).toBeVisible();
  await expect(page.getByText("ул. Баумана, 1")).toBeVisible();
});

test("late confirmation shows a clear error", async ({ page }) => {
  await page.goto("/requests/manage/mock-confirm-late");
  await page.getByRole("button", { name: "Подтверждаю запись" }).click();

  await expect(page.getByText("срок истёк", { exact: false })).toBeVisible();
});

test("unknown token shows not found without booking data", async ({ request }) => {
  const response = await request.get("/requests/manage/not-a-real-token");
  expect(response.status()).toBe(404);
  expect(await response.text()).not.toContain("Анна");
});
