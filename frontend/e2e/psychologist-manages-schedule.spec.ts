import { expect, test } from "@playwright/test";

const availableSlot = {
  id: 1,
  psychologist_id: 2,
  starts_at: "2030-01-01T07:00:00Z",
  ends_at: "2030-01-01T08:00:00Z",
  format: "online",
  status: "available",
  version: 1,
};

const heldSlot = {
  ...availableSlot,
  id: 2,
  starts_at: "2030-01-02T07:00:00Z",
  ends_at: "2030-01-02T08:00:00Z",
  status: "held",
};

test("psychologist can add a slot and cannot edit a held slot", async ({ page }) => {
  let savedSlot = { ...availableSlot };
  await page.route("**/api/v1/psychologist/slots", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([savedSlot, heldSlot]),
      });
      return;
    }
    const body = route.request().postDataJSON();
    savedSlot = {
      ...savedSlot,
      id: 3,
      starts_at: body.starts_at,
      ends_at: body.ends_at,
      format: body.format,
      status: "available",
      version: 1,
    };
    await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(savedSlot) });
  });
  await page.route("**/api/v1/psychologist/slots/1", async (route) => {
    const body = route.request().postDataJSON();
    savedSlot = { ...savedSlot, ...body, version: 2 };
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(savedSlot) });
  });

  await page.goto("/psychologist/schedule");
  await expect(page.getByText("Временно удерживается")).toBeVisible();
  await expect(page.getByRole("button", { name: "Изменить слот 2" })).toHaveCount(0);

  await page.getByRole("button", { name: "Добавить интервал" }).click();
  await page.getByLabel("Начало").fill("2030-01-03T10:00");
  await page.getByLabel("Окончание").fill("2030-01-03T11:00");
  await page.getByLabel("Формат консультации").selectOption("offline");
  await page.getByRole("button", { name: "Сохранить интервал" }).click();
  await expect(page.getByText("Интервал добавлен")).toBeVisible();

  await page.getByRole("button", { name: "Изменить слот 1" }).click();
  await page.getByLabel("Окончание").fill("2030-01-01T12:00");
  await page.getByRole("button", { name: "Сохранить изменения" }).click();
  await expect(page.getByText("Изменения сохранены")).toBeVisible();
});
