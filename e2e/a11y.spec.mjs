import { expect, test } from "@playwright/test";
import { expectNoSerious } from "./axe.mjs";
import { MAIN, availableProduct } from "./guest.mjs";
import { DEMO_COUPLE, signIn } from "./editor.mjs";

/**
 * C8 accessibility smoke. WCAG 2.0/2.1 A and AA.
 * Only serious and critical impacts fail; moderate and minor are ignored.
 */
test.describe("C8 accessibility", () => {
  test("the main demo guest list has no serious or critical violations", async ({
    page,
  }) => {
    await page.goto(MAIN);
    await expect(page.locator(availableProduct).first()).toBeVisible();
    await expectNoSerious(page);
  });

  test("the editor home has no serious or critical violations", async ({ page }) => {
    // Read-only: other specs share this couple.
    await signIn(page, DEMO_COUPLE);
    await page.goto("/editor");
    await expect(page.getByRole("link", { name: "מעקב מתנות", exact: true })).toBeVisible();
    await expectNoSerious(page);
  });
});
