import { expect, test } from "@playwright/test";

test("health page loads the Kazan psychology platform", async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("heading", { name: "Психологическая платформа в Казани" }),
  ).toBeVisible();
});
