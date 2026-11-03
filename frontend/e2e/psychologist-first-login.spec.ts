import { expect, test } from "@playwright/test";

test("psychologist replaces the invitation password at first login", async ({ page }) => {
  await page.route("**/api/v1/auth/login", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: 2,
        email: "anna@example.com",
        role: "psychologist",
        requires_password_change: true,
      }),
    });
  });
  await page.route("**/api/v1/auth/change-password", async (route) => {
    await route.fulfill({ status: 204, body: "" });
  });

  await page.goto("/login");
  await page.getByLabel("E-mail").fill("anna@example.com");
  await page.getByLabel("Пароль").fill("invitation-password");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/change-password$/);

  await page.getByLabel("Текущий пароль").fill("invitation-password");
  await page.getByLabel("Новый пароль", { exact: true }).fill("a-new-secure-password");
  await page.getByLabel("Повторите новый пароль").fill("a-new-secure-password");
  await page.getByRole("button", { name: "Сменить пароль" }).click();
  await expect(page.getByRole("status")).toHaveText("Пароль обновлён. Теперь войдите с новым паролем.");
});
