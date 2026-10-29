import { expect, test } from "@playwright/test";
import { MAIN, seedDemo } from "./guest.mjs";

/**
 * C4. The money surface.
 *
 * D13: the Bit number is not in the page. Opening the envelope and tapping
 * through to the reveal must produce the demo handle, not the generic toast.
 * D50: rails that share a number are one row, so the seeded reveal shows it once.
 * Group-gift amounts accept agorot, and the first chip can finish the remainder.
 */
test.describe("C4 guest money", () => {
  test.describe.configure({ mode: "serial" });

  test("the envelope reveal shows one payment number (D13, D50)", async ({ page }) => {
    await page.goto(MAIN);
    await page.locator("[data-testid='item-card'][data-kind='fund']").click();
    await page.getByRole("dialog").getByRole("button", { name: "₪100", exact: true }).click();
    await page.getByRole("button", { name: /לשלוח בביט/ }).click();

    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("050-123-4567")).toHaveCount(1);
    await expect(dialog.getByRole("button", { name: "העתקה" })).toHaveCount(1);
    await expect(page.getByText("משהו נתקע. לנסות שוב?")).toHaveCount(0);
  });

  test.describe("group gift", () => {
    test.beforeEach(async ({ page }) => {
      seedDemo();
      await page.goto(MAIN);
    });

    test("typing 12.5 records ₪12.50", async ({ page }) => {
      await page.locator("[data-testid='item-card'][data-kind='group']").click();
      const dialog = page.getByRole("dialog");
      await dialog.getByRole("button", { name: "סכום אחר" }).click();
      await dialog.getByRole("textbox", { name: "סכום אחר" }).fill("12.5");
      await dialog.getByRole("button", { name: "להשתתף במתנה" }).click();

      await expect(dialog.getByText("₪12.50")).toBeVisible();
      await dialog.getByRole("button", { name: "שלחתי", exact: true }).click();
      await expect(page.getByRole("heading", { name: "ברכה לנועה ואיתי" })).toBeVisible();
      await expect(page.getByText("משהו נתקע. לנסות שוב?")).toHaveCount(0);
    });

    test("the complete chip finishes the remaining sum", async ({ page }) => {
      await page.locator("[data-testid='item-card'][data-kind='group']").click();
      const dialog = page.getByRole("dialog");
      await dialog.getByRole("button", { name: /להשלים את הסכום/ }).click();
      await dialog.getByRole("button", { name: "להשתתף במתנה" }).click();
      await dialog.getByRole("button", { name: "שלחתי", exact: true }).click();
      await page.getByRole("button", { name: "לדלג" }).click();
      await page.getByRole("button", { name: "חזרה לרשימה" }).click();

      await page.locator("[data-testid='item-card'][data-kind='group']").click();
      await expect(page.getByText("המתנה הושלמה. תודה לכל מי שהשתתף")).toBeVisible();
      await expect(page.getByText("משהו נתקע. לנסות שוב?")).toHaveCount(0);
    });

    test("a fully funded group gift reads as done (TICKET-20261024-130015)", async ({
      page,
    }) => {
      const progress = page.getByText(/נתפסו \d+ מתוך \d+ פריטים/);
      const before = /נתפסו (\d+) מתוך (\d+)/.exec((await progress.textContent()) ?? "");
      if (!before) throw new Error("missing progress line");

      await page.locator("[data-testid='item-card'][data-kind='group']").click();
      const dialog = page.getByRole("dialog");
      await dialog.getByRole("button", { name: /להשלים את הסכום/ }).click();
      await dialog.getByRole("button", { name: "להשתתף במתנה" }).click();
      await dialog.getByRole("button", { name: "שלחתי", exact: true }).click();
      await page.getByRole("button", { name: "לדלג" }).click();
      await page.getByRole("button", { name: "חזרה לרשימה" }).click();

      await expect(progress).toHaveText(
        `נתפסו ${Number(before[1]) + 1} מתוך ${before[2]} פריטים`,
      );

      const card = page.locator("[data-testid='item-card'][data-kind='group']");
      await expect(card).toHaveAttribute("data-funded", "true");
      await expect(card).toHaveAttribute("data-claim", "available");
      await expect(card.getByText("הושלם", { exact: true })).toBeVisible();

      await page.getByRole("button", { name: "מה שעוד חסר", exact: true }).click();
      await expect(
        page.locator("[data-testid='item-card'][data-kind='group']"),
      ).toHaveCount(0);
      await expect(
        page.locator("[data-testid='item-card'][data-kind='product']").first(),
      ).toBeVisible();
    });
  });
});
