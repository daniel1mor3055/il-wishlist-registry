import { expect, test } from "@playwright/test";
import {
  SINGLE,
  availableProduct,
  continueToReport,
  heldProduct,
  holdUntilHandoff,
  muteShop,
  seedDemo,
} from "./guest.mjs";

/**
 * C3. The double-buy core, as the guest sees it.
 *
 * On the one-item registry so a leftover hold cannot hide behind a second
 * card. D33: leaving the handoff (X or ביטול) hands the unit back. D35:
 * dismissing the report keeps the hold, and the holder must see `שמור לך`,
 * not everyone else's `כבר נתפס`.
 */
test.describe("C3 guest hold", () => {
  test.describe.configure({ mode: "serial" });

  test.beforeEach(async ({ page }) => {
    seedDemo();
    await muteShop(page);
    await page.goto(SINGLE);
  });

  test("X on the handoff sheet releases the item (D33)", async ({ page }) => {
    await holdUntilHandoff(page);
    await page.getByRole("button", { name: "סגירה" }).click();

    await expect(page.locator(availableProduct)).toBeVisible();
    await expect(page.locator(heldProduct)).toHaveCount(0);
    await expect(page.getByText("כבר נתפס")).toHaveCount(0);
    await expect(page.getByText("שמור לך")).toHaveCount(0);

    await page.locator(availableProduct).click();
    await expect(page.getByRole("button", { name: "אני קונה את זה" })).toBeVisible();
  });

  test("a holds read answered before X cannot bring the released hold back (D33)", async ({
    page,
  }) => {
    const isHolds = (url) => new URL(url).pathname.endsWith("/holds");
    let reserved = false;
    let staleReads = 0;
    page.on("response", (response) => {
      const { pathname } = new URL(response.url());
      if (response.request().method() === "POST" && pathname.endsWith("/reservations"))
        reserved = true;
    });
    page.on("request", (request) => {
      if (reserved && isHolds(request.url())) staleReads += 1;
    });

    let deliverHolds;
    const holdsGate = new Promise((resolve) => (deliverHolds = resolve));
    await page.route(isHolds, async (route) => {
      const response = await route.fetch();
      await holdsGate;
      await route.fulfill({ response });
    });
    let sendRelease;
    const releaseGate = new Promise((resolve) => (sendRelease = resolve));
    await page.route(/\/reservations\/[^/]+$/, async (route) => {
      if (route.request().method() !== "DELETE") return route.fallback();
      await releaseGate;
      await route.continue();
    });

    await holdUntilHandoff(page);
    await expect.poll(() => staleReads).toBeGreaterThan(0);
    await page.getByRole("button", { name: "סגירה" }).click();
    await expect(page.locator(availableProduct)).toBeVisible();

    const delivered = page.waitForResponse((response) => isHolds(response.url()));
    deliverHolds();
    await delivered;

    await page.locator(availableProduct).click();
    await expect(page.getByRole("button", { name: "אני קונה את זה" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "האם רכשת את הפריט?" })).toHaveCount(0);
    sendRelease();
  });

  test("a page refresh answered before X cannot show the released item as taken (D33)", async ({
    page,
  }) => {
    let reserved = false;
    page.on("request", (request) => {
      if (request.method() === "POST" && new URL(request.url()).pathname.endsWith("/reservations"))
        reserved = true;
    });

    let deliverRefresh;
    const refreshGate = new Promise((resolve) => (deliverRefresh = resolve));
    await page.route(
      (url) => new URL(url).pathname === SINGLE,
      async (route) => {
        if (!reserved || route.request().headers().rsc !== "1") return route.fallback();
        const response = await route.fetch();
        await refreshGate;
        await route.fulfill({ response });
      },
    );
    let sendRelease;
    const releaseGate = new Promise((resolve) => (sendRelease = resolve));
    await page.route(/\/reservations\/[^/]+$/, async (route) => {
      if (route.request().method() !== "DELETE") return route.fallback();
      await releaseGate;
      await route.continue();
    });

    await holdUntilHandoff(page);
    await expect(page.getByRole("button", { name: /להמשיך לאתר/ })).toBeEnabled();
    await page.getByRole("button", { name: "סגירה" }).click();
    deliverRefresh();
    await expect(page.getByRole("progressbar", { name: /נתפסו 1 / })).toBeVisible();

    await expect(page.locator(availableProduct)).toBeVisible();
    await expect(page.getByText("כבר נתפס")).toHaveCount(0);
    await page.locator(availableProduct).click();
    await expect(page.getByRole("button", { name: "אני קונה את זה" })).toBeVisible();
    sendRelease();
    await expect(page.getByRole("progressbar", { name: /נתפסו 0 / })).toBeVisible();
    await expect(page.locator(availableProduct)).toBeVisible();
  });

  test("ESC on the report keeps the hold as שמור לך, not כבר נתפס (D35)", async ({
    page,
  }) => {
    await holdUntilHandoff(page);
    await continueToReport(page);
    await page.keyboard.press("Escape");

    await expect(page.locator(heldProduct)).toBeVisible();
    await expect(page.getByText("שמור לך")).toBeVisible();
    await expect(page.getByText("כבר נתפס")).toHaveCount(0);

    await page.locator(heldProduct).click();
    await expect(page.getByRole("heading", { name: "האם רכשת את הפריט?" })).toBeVisible();
  });

  test("X on the report is the same as ESC (D35)", async ({ page }) => {
    await holdUntilHandoff(page);
    await continueToReport(page);
    await page.getByRole("button", { name: "סגירה" }).click();

    await expect(page.locator(heldProduct)).toBeVisible();
    await expect(page.getByText("שמור לך")).toBeVisible();
    await expect(page.getByText("כבר נתפס")).toHaveCount(0);
  });

  test("releasing then holding again still opens the shop", async ({ page }) => {
    await holdUntilHandoff(page);
    await continueToReport(page);
    await page.getByRole("button", { name: "לא רכשתי, לשחרר את הפריט" }).click();
    await expect(page.locator(availableProduct)).toBeVisible();

    await holdUntilHandoff(page);
    await expect(page.getByRole("button", { name: /להמשיך לאתר/ })).toBeEnabled();
  });
});
