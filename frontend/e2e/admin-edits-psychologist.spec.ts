import { expect, test } from "@playwright/test";

test("admin can edit a psychologist profile", async ({ page }) => {
  await page.route("**/api/v1/admin/psychologists/2/slots", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
      return;
    }
    const body = route.request().postDataJSON();
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({ id: 4, psychologist_id: 2, ...body, status: "available", version: 1 }),
    });
  });
  await page.route("**/api/v1/admin/psychologists/2", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: 3,
          user_id: 2,
          slug: "anna-smirnova",
          display_name: "Анна Смирнова",
          bio: "",
          price_rub: 3500,
          formats: ["online"],
          neighborhood: "Центр",
          exact_address: "ул. Баумана, 1",
          status: "draft",
        }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: 3,
        user_id: 2,
        slug: "anna-smirnova",
        display_name: "Анна Смирнова",
        bio: "Работает с тревогой",
        price_rub: 4000,
        formats: ["online"],
        neighborhood: "Центр",
        exact_address: "ул. Баумана, 1",
        status: "draft",
      }),
    });
  });

  await page.goto("/admin/psychologists/2");
  await page.getByLabel("Описание профиля").fill("Работает с тревогой");
  await page.getByLabel("Цена консультации, ₽").fill("4000");
  await page.getByRole("button", { name: "Сохранить изменения" }).click();
  await expect(page.getByRole("status")).toHaveText("Изменения сохранены");

  await page.getByRole("button", { name: "Добавить интервал" }).click();
  await page.getByLabel("Начало").fill("2030-01-03T10:00");
  await page.getByLabel("Окончание").fill("2030-01-03T11:00");
  await page.getByRole("button", { name: "Сохранить интервал" }).click();
  await expect(page.getByText("Интервал добавлен")).toBeVisible();
});
