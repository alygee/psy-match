import { expect, test } from "@playwright/test";

test("admin can invite and publish a psychologist", async ({ page }) => {
  await page.route("**/api/v1/auth/login", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ id: 1, email: "admin@example.test", role: "admin" }),
    });
  });
  await page.route("**/api/v1/admin/psychologists", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
      return;
    }
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({
        id: 2,
        email: "anna@example.test",
        temporary_password: "one-time-password",
        profile: { id: 3, status: "draft", slug: "anna-smirnova" },
      }),
    });
  });
  await page.route("**/api/v1/admin/psychologists/2/publish", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ id: 3, status: "published", slug: "anna-smirnova" }),
    });
  });

  await page.goto("/login");
  await page.getByLabel("E-mail").fill("admin@example.test");
  await page.getByLabel("Пароль").fill("correct-password");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/admin\/psychologists$/);

  await page.getByLabel("E-mail психолога").fill("anna@example.test");
  await page.getByLabel("Имя в профиле").fill("Анна Смирнова");
  await page.getByLabel("Ссылка профиля").fill("anna-smirnova");
  await page.getByLabel("Цена консультации, ₽").fill("3500");
  await page.getByLabel("Район или станция метро").fill("Центр");
  await page.getByLabel("Точный адрес кабинета").fill("ул. Баумана, 1");
  await page.getByRole("button", { name: "Пригласить психолога" }).click();
  await expect(page.getByText("one-time-password")).toBeVisible();

  await page.getByRole("button", { name: "Опубликовать профиль" }).click();
  await expect(page.getByText("Профиль опубликован")).toBeVisible();
});

test("admin can find a previously invited psychologist", async ({ page }) => {
  await page.route("**/api/v1/admin/psychologists", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([
        {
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
        },
      ]),
    });
  });

  await page.goto("/admin/psychologists");
  await expect(page.getByRole("heading", { name: "Анна Смирнова" })).toBeVisible({ timeout: 5000 });
  await page.getByRole("link", { name: "Открыть профиль Анна Смирнова" }).click();
  await expect(page).toHaveURL(/\/admin\/psychologists\/2$/);
});
