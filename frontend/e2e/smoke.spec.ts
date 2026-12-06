import { expect, test } from "@playwright/test";

/** F1 gate: hero + theme toggle exist, toggle actually switches theme class. */
test("home page renders hero and theme toggle", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("hero")).toBeVisible();
  await expect(page.getByTestId("theme-toggle")).toBeVisible();
  await expect(page.getByTestId("api-status")).toBeVisible();
});

test("theme toggle switches the html theme class", async ({ page }) => {
  await page.goto("/");
  const themeToggle = page.getByTestId("theme-toggle");
  await expect(themeToggle).toBeVisible();

  const html = page.locator("html");
  const before = (await html.getAttribute("class")) ?? "";
  await themeToggle.click();
  await expect
    .poll(async () => (await html.getAttribute("class")) ?? "")
    .not.toBe(before);
});
