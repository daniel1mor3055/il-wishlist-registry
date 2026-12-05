import { expect, test } from "@playwright/test";
import { expectNoSerious } from "./axe.mjs";
import { MAIN, availableProduct } from "./guest.mjs";

/** Deploy: privacy notice at /privacy, linked from sign-in and the guest footer. */
test.describe("deploy privacy notice", () => {
  test("the notice names the contact address", async ({ page }) => {
    await page.goto("/privacy");
    await expect(
      page.getByRole("heading", { level: 1, name: "מדיניות פרטיות" }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "daniel.3.mor@gmail.com" }).first(),
    ).toHaveAttribute("href", "mailto:daniel.3.mor@gmail.com");
  });

  test("the sign-in screen links to the notice", async ({ page }) => {
    await page.goto("/editor/enter");
    const link = page.getByTestId("privacy-link");
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute("href", "/privacy");
    await expect(link).toHaveText("מדיניות פרטיות");
  });

  test("the guest list footer links to the notice", async ({ page }) => {
    await page.goto(MAIN);
    await expect(page.locator(availableProduct).first()).toBeVisible();
    const link = page.getByTestId("privacy-link");
    await link.scrollIntoViewIfNeeded();
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute("href", "/privacy");
  });

  test("the notice has no serious or critical violations", async ({ page }) => {
    await page.goto("/privacy");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoSerious(page);
  });
});
