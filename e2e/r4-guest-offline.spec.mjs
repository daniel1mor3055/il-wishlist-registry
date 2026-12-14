import { expect, test } from "@playwright/test";
import { MAIN } from "./guest.mjs";

/**
 * R4. Offline while browsing keeps the rendered list and offers retry (G10).
 * The holds GET is the client effect, so the offline listener is attached
 * before the network drops. Read-only.
 */
test.describe("R4 guest offline", () => {
  test("offline keeps the list and offers retry", async ({ page, context }) => {
    const holds = page.waitForResponse(
      (res) => res.url().includes("/holds") && res.request().method() === "GET",
    );
    await page.goto(MAIN);
    await holds;

    const card = page.locator("[data-testid='item-card']").first();
    await expect(card).toBeVisible();

    await context.setOffline(true);
    const offline = page.getByTestId("grid-offline");
    await expect(offline).toBeVisible();
    await expect(offline).toContainText("משהו נתקע. לנסות שוב?");
    await expect(card).toBeVisible();

    await context.setOffline(false);
    await expect(offline).toHaveCount(0);
    await expect(card).toBeVisible();
  });
});
