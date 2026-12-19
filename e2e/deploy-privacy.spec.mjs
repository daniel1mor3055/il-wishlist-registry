import { expect, test } from "@playwright/test";
import { expectNoSerious } from "./axe.mjs";
import { MAIN, availableProduct } from "./guest.mjs";

async function expectLegalLinks(page) {
  const nav = page.getByRole("navigation", { name: "פרטיות ותנאי שימוש" });
  for (const [route, title] of [
    ["privacy", "מדיניות פרטיות"],
    ["terms", "תנאי שימוש"],
  ]) {
    const link = nav.getByTestId(`${route}-link`);
    await expect(link).toBeVisible();
    await expect(link).toHaveAccessibleName(title);
    await expect(link).toHaveAttribute("href", `/${route}`);
  }
}

test.describe("pilot privacy and terms", () => {
  test("sign-in links to both documents", async ({ page }) => {
    await page.goto("/editor/enter");
    await expectLegalLinks(page);
  });

  test("the guest list footer links to both documents", async ({ page }) => {
    await page.goto(MAIN);
    await expect(page.locator(availableProduct).first()).toBeVisible();
    const footer = page.locator("footer");
    await footer.getByTestId("privacy-link").scrollIntoViewIfNeeded();
    await expectLegalLinks(footer);
  });

  test("D13/D49/D56/D72/D73: reveals, closing, limits, retention and requests", async ({ page }) => {
    await page.goto("/privacy");
    const notice = page.getByRole("main");
    await expect(notice).toContainText("כל מי שיש לו קישור לרשימה פתוחה");
    await expect(notice).toContainText("אין בדיקת זהות או הוכחת קנייה");
    await expect(notice).toContainText("גם אחרי סגירת הרשימה אפשר לבקש את כתובת המשלוח");
    await expect(notice).toContainText("את כתובת ה־IP עצמה אנחנו לא שומרים");
    await expect(notice).toContainText("רישומי משלוח מיילים בני יותר מיומיים");
    await expect(notice).toContainText("לעיון במידע עליכם, לתיקון או למחיקה");
    await expect(notice).toContainText("אין עדיין כלי למחיקה עצמית");
    await expect(notice).toContainText("עוגיות רק לתפעול השירות");
    for (const processor of ["Railway", "Brevo", "Sentry", "Grafana"]) {
      await expect(notice).toContainText(processor);
    }
  });

  test("D11: terms explain shop purchases, direct transfers and reports", async ({ page }) => {
    await page.goto("/terms");
    const terms = page.getByRole("main");
    await expect(terms).toContainText("קונים באתר החנות");
    await expect(terms).toContainText("ישירות לזוג בביט או בפייבוקס");
    await expect(terms).toContainText("הסימון באתר אינו אישור תשלום");
  });

  for (const [path, title, other] of [
    ["/privacy", "מדיניות פרטיות", "/terms"],
    ["/terms", "תנאי שימוש", "/privacy"],
  ]) {
    test(`${path} is accessible and links to the operator and ${other}`, async ({ page }) => {
      await page.goto(path);
      await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
      await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
      await expect(
        page.getByRole("link", { name: "daniel.3.mor@gmail.com" }),
      ).toHaveAttribute("href", "mailto:daniel.3.mor@gmail.com");
      await expect(page.getByRole("navigation").getByRole("link")).toHaveAttribute(
        "href",
        other,
      );
      await expectNoSerious(page);
    });
  }
});
