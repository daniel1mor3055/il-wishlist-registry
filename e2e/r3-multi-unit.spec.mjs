import { expect, test } from "@playwright/test";
import { createDraftList, ownerSlug, signIn } from "./editor.mjs";
import { availableProduct, muteShop } from "./guest.mjs";

/**
 * TICKET-20261024-130016. A guest picks how many units to hold, in one tap (D63).
 * A fresh couple, so the spec does not depend on a shared demo ledger.
 */
test.describe("multi-unit hold", () => {
  test.describe.configure({ mode: "serial" });

  test("a guest holds two units and reports them bought (TICKET-20261024-130016, D63)", async ({
    page,
  }) => {
    await muteShop(page);
    await signIn(page, `r3-units-${Date.now()}@example.com`);
    await createDraftList(page, "מיה ויואב");

    await page.getByRole("link", { name: "להוסיף פריט" }).click();
    await page.getByRole("button", { name: "משהו אחר" }).click();
    await page.getByLabel("מה זה?").fill("בגדי גוף");
    await page.getByRole("button", { name: "להוסיף לרשימה" }).click();
    await page.waitForURL(/\/editor\/?$/);

    await page.getByRole("link", { name: "בגדי גוף" }).click();
    await expect(page.getByTestId("quantity-value")).toHaveText("1");
    await page.getByRole("button", { name: "עוד", exact: true }).click();
    await expect(page.getByTestId("quantity-value")).toHaveText("2");
    await page.getByRole("button", { name: "לשמור" }).click();
    await expect(page.getByRole("status")).toHaveText("נשמר");
    await page.getByRole("link", { name: "חזרה", exact: true }).click();
    await page.waitForURL(/\/editor\/?$/);

    await page.getByRole("button", { name: "לפרסם את הרשימה" }).click();
    await expect(page.getByText("הרשימה פורסמה")).toBeVisible();
    const slug = await ownerSlug(page);

    await page.goto(`/r/${slug}`);
    await page.locator(availableProduct).click();
    await expect(page.getByText("כמה יחידות?")).toBeVisible();
    await expect(page.getByTestId("quantity-value")).toHaveText("1");
    await page.getByRole("button", { name: "עוד", exact: true }).click();
    await expect(page.getByTestId("quantity-value")).toHaveText("2");
    await page.getByRole("button", { name: "אני קונה את זה" }).click();
    await expect(page.getByText("שמרת לך 2 יחידות")).toBeVisible();

    await page.getByRole("button", { name: /להמשיך לאתר/ }).click();
    await page.getByRole("button", { name: "כן, רכשתי" }).click();
    await page.getByRole("button", { name: "לדלג" }).click();
    await page.getByRole("button", { name: "חזרה לרשימה" }).click();

    const card = page.locator("[data-testid='item-card'][data-claim='purchased']");
    await expect(card).toBeVisible();
    await expect(card).toContainText("נרכשו 2 יחידות");
  });
});
