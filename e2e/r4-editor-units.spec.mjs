import { expect, test } from "@playwright/test";
import { DEMO_COUPLE, signIn } from "./editor.mjs";

/**
 * Claimed units of a multi-unit product show on the list itself (D63).
 * Read-only on the seeded demo couple, so this file can run in parallel.
 */
test.describe("editor units taken", () => {
  test("multi-unit row shows units taken (D63)", async ({ page }) => {
    await signIn(page, DEMO_COUPLE);
    await page.goto("/editor");

    const row = page.locator("li").filter({ hasText: "בקבוק האכלה ערמוני 330 מל" });
    await expect(row).toBeVisible();
    await expect(row).toContainText("2 מתוך 4 נתפסו");
    await expect(row).not.toContainText("× 4");
    await expect(row.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "50");
  });
});
