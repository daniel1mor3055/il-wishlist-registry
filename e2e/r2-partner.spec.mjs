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
    await expect(page.getByTestId("partners-member")).toContainText("(אתם)");
    await expect(page.getByTestId("partners-member")).toContainText("בעלים");

    await page.getByLabel("להוסיף שותף או שותפה לפי מייל").fill(partner);
    await page.getByRole("button", { name: "להזמין", exact: true }).click();
    const invite = page.getByTestId("partners-invite");
    await expect(invite).toContainText(partner);
    await expect(page.getByTestId("spam-hint")).toHaveText(
      "כדאי להציץ גם בתיקיית הספאם.",
    );
    await expect(page.getByLabel("להוסיף שותף או שותפה לפי מייל")).toHaveCount(0);

    await invite.getByRole("button", { name: "בהמתנה" }).click();
    await expect(page.getByRole("menuitem", { name: "לשלוח שוב" })).toBeVisible();
    await expect(page.getByRole("menuitem", { name: "לבטל הזמנה" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("menu")).toHaveCount(0);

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

      await partnerPage.goto("/editor/partners");
      const yours = partnerPage.getByTestId("partners-member").filter({ hasText: partner });
      await expect(yours).toContainText("(אתם)");
      await yours.getByRole("button", { name: "עריכה" }).click();
      await expect(partnerPage.getByRole("menuitem", { name: "לעזוב את הרשימה" })).toBeVisible();
      await expect(partnerPage.getByRole("menuitem", { name: "להסיר" })).toHaveCount(0);
      await partnerPage.keyboard.press("Escape");

      await page.goto("/editor/partners");
      await page
        .getByTestId("partners-member")
        .filter({ hasText: partner })
        .getByRole("button", { name: "עריכה" })
        .click();
      await page.getByRole("menuitem", { name: "להסיר" }).click();
      await page.getByRole("button", { name: "כן, להסיר" }).click();
      await expect(page.getByText(partner)).toHaveCount(0);

      await partnerPage.goto("/editor");
      await expect(partnerPage).toHaveURL(/\/editor\/enter/);
    } finally {
      await partnerContext.close();
    }
  });
});
