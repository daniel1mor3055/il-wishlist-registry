import { expect, test } from "@playwright/test";
import { CLOSED, MAIN, availableProduct, seedDemo } from "./guest.mjs";

/**
 * R4. A shared link must not scroll sideways on a phone (TICKET-20261214-153002).
 *
 * Production broke on a couple whose name was an email: one unbreakable word
 * widened the hero and the sticky bar. The page root clips overflow-x as a
 * backstop, so the escape check ignores that root to keep catching the cause.
 * Inputs stay at 16px or iOS zooms on focus and the page pans sideways.
 * Read-only, except the input check reseeds: C4 completes the one group gift.
 */
test.use({ viewport: { width: 375, height: 800 } });

async function expectFits(page) {
  const fit = await page.evaluate(() => {
    const root = document.documentElement;
    const vw = root.clientWidth;
    const main = document.querySelector("main");
    const contained = (el) => {
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
        if (p !== main && getComputedStyle(p).overflowX !== "visible") return true;
      }
      return false;
    };
    const escaped = [...document.querySelectorAll("body *")]
      .filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && (r.left < -1 || r.right > vw + 1);
      })
      .filter((el) => !contained(el))
      .map((el) => `${el.tagName.toLowerCase()} "${(el.textContent ?? "").trim().slice(0, 40)}"`);
    return { scrollWidth: root.scrollWidth, clientWidth: vw, escaped };
  });
  expect(fit.scrollWidth).toBeLessThanOrEqual(fit.clientWidth);
  expect(fit.escaped).toEqual([]);
}

async function expectInputsAtLeast16px(page) {
  const sizes = await page
    .locator("input:visible, textarea:visible, select:visible")
    .evaluateAll((els) => els.map((el) => parseFloat(getComputedStyle(el).fontSize)));
  expect(sizes.length).toBeGreaterThan(0);
  for (const size of sizes) expect(size).toBeGreaterThanOrEqual(16);
}

test.describe("R4 guest fit", () => {
  test("guest page fits the phone width (TICKET-20261214-153002)", async ({ page }) => {
    await page.goto(MAIN);
    await expectFits(page);

    await page.locator(availableProduct).first().click();
    await expect(page.getByRole("button", { name: "אני קונה את זה" })).toBeVisible();
    await expectFits(page);
  });

  test("a closed list fits the phone width (TICKET-20261214-153002)", async ({ page }) => {
    await page.goto(CLOSED);
    await expect(page.getByText("הרשימה נסגרה. תודה לכל מי שהשתתף")).toBeVisible();
    await expectFits(page);
  });

  test("guest inputs are 16px so iOS does not zoom (TICKET-20261214-153002)", async ({
    page,
  }) => {
    seedDemo();
    await page.goto(MAIN);
    await expect(
      page.locator("[data-testid='item-card'][data-kind='group']"),
    ).not.toHaveAttribute("data-funded", "true");
    for (const kind of ["fund", "group"]) {
      await page.locator(`[data-testid='item-card'][data-kind='${kind}']`).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByRole("button", { name: "סכום אחר" }).click();
      await expect(dialog.getByRole("textbox", { name: "סכום אחר" })).toBeVisible();
      await expectInputsAtLeast16px(page);
      await expectFits(page);
      await dialog.getByRole("button", { name: "סגירה" }).first().click();
      await expect(dialog).toHaveCount(0);
    }
  });
});
