import { expect, test } from "@playwright/test";
import { latestMagicLink } from "./editor.mjs";

/**
 * D71. A mail scanner's GET must not spend the single-use token.
 * Local SIGNUP_ALLOWLIST is empty, so a fresh address is mailed (D69).
 */
test.describe("D71 magic link continue", () => {
  test.describe.configure({ mode: "serial" });

  test("D71 a scanner GET does not sign in; the continue tap opens the wizard", async ({
    page,
    request,
  }) => {
    const address = `r4-continue-${Date.now()}@example.com`;
    await page.goto("/editor/enter");
    await page.locator("input[type='email']").fill(address);
    await page.getByRole("button", { name: "לשלוח לי קישור" }).click();
    await page.getByText("שלחנו קישור").waitFor();

    const link = await latestMagicLink(address);
    const token = new URL(link, "http://localhost").searchParams.get("token");
    expect(token).toBeTruthy();

    const scanned = await request.get(link, { maxRedirects: 0 });
    expect(scanned.status()).toBe(307);
    expect(scanned.headers().location).toBe(
      `/editor/enter/continue?token=${encodeURIComponent(token)}`,
    );
    const setsSession = scanned.headersArray().some((header) => {
      if (header.name.toLowerCase() !== "set-cookie") return false;
      return header.value.split(";")[0].trim().startsWith("sess=");
    });
    expect(setsSession).toBe(false);

    await page.goto(link);
    const cont = page.getByTestId("continue-sign-in");
    await expect(cont).toBeVisible();
    await expect(cont).toHaveText("להמשיך לרשימה");
    await cont.click();
    await page.waitForURL(/\/editor\/new\/?$/);
    await expect(page.getByRole("heading", { name: "בואו נתחיל" })).toBeVisible();
  });
});
