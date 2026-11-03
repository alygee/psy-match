import { expect, test } from "@playwright/test";

const EXACT_ADDRESS_FRAGMENT = "Баумана";

test("catalog lists published psychologists and filters by format", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Анна Смирнова" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Иван Петров" })).toBeVisible();
  await expect(page.getByText("3 500 ₽", { exact: false })).toBeVisible();

  await page.getByLabel("Формат").selectOption("offline");
  await page.getByRole("button", { name: "Показать" }).click();
  await expect(page).toHaveURL(/format=offline/);
  await expect(page.getByRole("link", { name: "Иван Петров" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Анна Смирнова" })).toBeVisible();
});

test("catalog filters by date", async ({ page }) => {
  await page.goto("/?date=2030-01-03");
  await expect(page.getByRole("link", { name: "Иван Петров" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Анна Смирнова" })).toHaveCount(0);
});

test("profile page is server-rendered with SEO metadata and no exact address", async ({ page, request }) => {
  const html = await (await request.get("/psychologists/anna-smirnova")).text();
  expect(html).toContain("Анна Смирнова — психолог в Казани");
  expect(html).toContain('property="og:title"');
  expect(html).toContain("Центр, м. Кремлёвская");
  expect(html).not.toContain(EXACT_ADDRESS_FRAGMENT);

  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/psychologists/anna-smirnova");
  await expect(page.getByRole("heading", { name: "Анна Смирнова" })).toBeVisible();
  await expect(page.getByText("Очно", { exact: true })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("unknown profile returns 404", async ({ request }) => {
  expect((await request.get("/psychologists/missing")).status()).toBe(404);
});

test("sitemap lists published profiles and robots hides private areas", async ({ request }) => {
  const sitemap = await (await request.get("/sitemap.xml")).text();
  expect(sitemap).toContain("/psychologists/anna-smirnova");
  expect(sitemap).toContain("/psychologists/ivan-petrov");
  expect(sitemap).not.toContain(EXACT_ADDRESS_FRAGMENT);

  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain("Disallow: /admin");
  expect(robots).toContain("Disallow: /psychologist/");
  expect(robots).toContain("Sitemap:");

  const loginHtml = await (await request.get("/login")).text();
  expect(loginHtml).toMatch(/<meta name="robots" content="noindex, nofollow"/);
});
