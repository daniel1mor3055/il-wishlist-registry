import { expect, test } from "@playwright/test";
import { createDraftList, latestMagicLink, signIn } from "./editor.mjs";

test.describe("a partner joins the same list (D65)", () => {
  test.describe.configure({ mode: "serial" });

  test("the owner invites by email, the partner joins, and the owner can remove them", async ({
    page,
    browser,
  }) => {
    const names = `רותם וגל ${Date.now()}`;
    const owner = `r2-owner-${Date.now()}@example.com`;
    const partner = `r2-partner-${Date.now()}@example.com`;

    await signIn(page, owner);
    await createDraftList(page, names);

    await page.goto("/editor/settings");
    await page.getByRole("link", { name: "שותפים לרשימה" }).click();
    await expect(page.getByRole("heading", { name: "שותפים לרשימה" })).toBeVisible();

    await page.getByLabel("אימייל").fill(partner);
    await page.getByRole("button", { name: "לשלוח הזמנה" }).click();
    await expect(page.getByText(partner)).toBeVisible();

    const partnerContext = await browser.newContext();
    const partnerPage = await partnerContext.newPage();
    try {
      await partnerPage.goto(await latestMagicLink(partner));
      await expect(
        partnerPage.getByRole("heading", {
          name: `${names} מזמינים אותך לערוך את הרשימה שלהם`,
        }),
      ).toBeVisible();
      await partnerPage.getByRole("button", { name: "להצטרף לרשימה" }).click();
      await partnerPage.waitForURL(/\/editor\/?$/);
      await expect(partnerPage.getByText(names)).toBeVisible();

      await page.goto("/editor/partners");
      await page.getByRole("button", { name: "להסיר" }).click();
      await page.getByRole("button", { name: "כן, להסיר" }).click();
      await expect(page.getByText(partner)).toHaveCount(0);

      await partnerPage.goto("/editor");
      await expect(partnerPage).toHaveURL(/\/editor\/enter/);
    } finally {
      await partnerContext.close();
    }
  });
});
