import { expect, test } from "@playwright/test";
import { MAIN } from "./guest.mjs";

const BOTTLE = "בקבוק האכלה ערמוני 330 מל";
const BOTTLE_URL = "https://www.shilav.co.il/products/בקבוק-האכלה-ערמוני-330-מל";

/**
 * A guest can open the shop listing from the item sheet before reserving.
 * Read-only: opening the sheet must not start a hold or the G4 handoff.
 */
test.describe("guest shop inspect", () => {
  test("item detail links to the shop before a hold", async ({ page }) => {
    await page.goto(MAIN);
    await page.locator("[data-testid='item-card']").filter({ hasText: BOTTLE }).click();

    const sheet = page.getByRole("dialog");
    const link = sheet.getByTestId("detail-view-on-site");
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute("href", BOTTLE_URL);
    await expect(link).toHaveAttribute("target", "_blank");
    await expect(link).toHaveAttribute("rel", "noopener noreferrer");
    await expect(link).toHaveText("לראות באתר שילב");

    await expect(sheet.getByRole("button", { name: "אני קונה את זה" })).toBeVisible();
    await expect(sheet.getByRole("heading", { name: "הפריט נשמר לך" })).toHaveCount(0);
  });
});
