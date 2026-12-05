import { expect, test } from "@playwright/test";
import { createDraftList, signIn } from "./editor.mjs";

/**
 * TICKET-20261024-130010. The live catalog changes weekly, so this checks
 * relationships on the page (URL, store labels, a brand's own facet count)
 * and never a fixed product or an exact total.
 */
test.describe("catalog filters (TICKET-20261024-130010)", () => {
  test.describe.configure({ mode: "serial" });

  test("store chips and the filter sheet narrow the catalog (TICKET-20261024-130010)", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    await signIn(page, `r3-filters-${Date.now()}@example.com`);
    await createDraftList(page, "נועה ואור");
    await page.getByRole("link", { name: "להוסיף פריט" }).click();
    await expect(page.getByTestId("needs-home")).toBeVisible();
    const box = page.getByRole("search").getByRole("combobox");
    await box.fill("שמיכה");
    await box.press("Enter");
    await expect(page.getByTestId("catalog-result-count")).toBeVisible();

    const shilav = page.getByRole("button", { name: "שילב" });
    const agalis = page.getByRole("button", { name: "עגליס" });
    await shilav.scrollIntoViewIfNeeded();
    await shilav.click();
    await agalis.scrollIntoViewIfNeeded();
    await agalis.click();
    await expect
      .poll(() => new URL(page.url()).searchParams.getAll("chain").sort())
      .toEqual(["agalis", "shilav"]);
    await expect(page.getByTestId("catalog-result-count")).toBeVisible();

    const labels = page.getByTestId("catalog-results").getByTestId("store-label");
    await expect.poll(async () => labels.count()).toBeGreaterThan(0);
    await expect
      .poll(async () => {
        const names = (await labels.allInnerTexts()).map((name) => name.trim());
        return (
          names.length > 0 && names.every((name) => name === "שילב" || name === "עגליס")
        );
      })
      .toBe(true);

    const before = await readTotal(page.getByTestId("catalog-result-count"));
    await page.getByRole("button", { name: "סינון" }).click();
    const dialog = page.getByRole("dialog", { name: "סינון" });
    await expect(dialog).toBeVisible();
    const region = dialog.getByRole("region", { name: "מותג" });
    const row = region
      .locator("label")
      .filter({ has: page.getByRole("checkbox") })
      .first();
    const expected = await readLastNumber(row);
    await row.scrollIntoViewIfNeeded();
    await row.click();
    await expect(row.getByRole("checkbox")).toBeChecked();
    await dialog.getByRole("button", { name: /להציג/ }).click();
    await expect(dialog).toHaveCount(0);
    await expect
      .poll(() => new URL(page.url()).searchParams.getAll("vendor").length)
      .toBeGreaterThan(0);

    await expect
      .poll(async () => readTotal(page.getByTestId("catalog-result-count")))
      .toBe(expected);
    expect(await readTotal(page.getByTestId("catalog-result-count"))).toBeLessThanOrEqual(
      before,
    );

    await page.getByRole("button", { name: "הכול", exact: true }).click();
    await expect.poll(() => new URL(page.url()).searchParams.getAll("chain")).toEqual([]);
    await expect
      .poll(() => new URL(page.url()).searchParams.getAll("vendor"))
      .toEqual([]);
    await expect(page.getByRole("button", { name: "הכול", exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(shilav).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByRole("button", { name: "עגליס" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  test("the add screen opens on needs, and a found product shows it is already on the list (D66)", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    await signIn(page, `r3-needs-${Date.now()}@example.com`);
    await createDraftList(page, "נועה ואור");
    await page.getByRole("link", { name: "להוסיף פריט" }).click();

    const needs = page.getByTestId("needs-home");
    await expect(needs).toBeVisible();
    await expect(page.getByTestId("catalog-result-count")).toHaveCount(0);
    const cribs = needs.locator("[data-testid='need-row'][data-need='cribs']");
    await expect(cribs).not.toContainText("יש ברשימה");

    await cribs.click();
    await expect
      .poll(() => new URL(page.url()).searchParams.get("subcategory"))
      .toBe("cribs");
    await expect(page.getByTestId("subcategory-header")).toContainText("מיטות תינוק");
    const results = page.getByTestId("catalog-results");
    const first = results.getByRole("listitem").first();
    await expect(first.getByTestId("card-title")).toHaveText(/^מיט[הת]/);

    const title = (await first.getByTestId("card-title").innerText()).trim();
    await first.getByRole("button", { name: "להוסיף" }).click();
    const colours = page.getByTestId("colour-options");
    if (await colours.isVisible().catch(() => false)) {
      await colours.getByRole("button").first().click();
    }
    await expect(first.getByRole("button", { name: "נוסף לרשימה" })).toBeVisible();

    await page.reload();
    const again = results.getByRole("listitem").filter({ hasText: title }).first();
    await expect(again.getByRole("button", { name: "כבר ברשימה" })).toBeDisabled();

    await page.getByRole("button", { name: "כל הצרכים" }).click();
    await expect(
      needs.locator("[data-testid='need-row'][data-need='cribs']"),
    ).toContainText("יש ברשימה");
  });

  test("other needs sit behind one row per department, and the search box suggests needs (D66)", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    await signIn(page, `r3-suggest-${Date.now()}@example.com`);
    await createDraftList(page, "נועה ואור");
    await page.getByRole("link", { name: "להוסיף פריט" }).click();

    const needs = page.getByTestId("needs-home");
    await expect(needs).toBeVisible();
    await expect(needs.getByTestId("need-chip")).toHaveCount(0);
    const more = needs.getByTestId("need-more").first();
    await expect(more).toHaveAttribute("aria-expanded", "false");
    await more.click();
    await expect(more).toHaveAttribute("aria-expanded", "true");
    const compact = needs.getByTestId("need-compact").first();
    await expect(compact).toBeVisible();

    const box = page.getByRole("search").getByRole("combobox");
    await box.fill("טיול");
    const option = page.getByRole("option", { name: /טיולונים/ });
    await expect(option).toBeVisible();
    await option.click();
    await expect
      .poll(() => new URL(page.url()).searchParams.get("subcategory"))
      .toBe("light_strollers");
    expect(new URL(page.url()).searchParams.get("q")).toBeNull();
    await expect(page.getByTestId("subcategory-header")).toContainText("טיולונים");

    await box.fill("סל כביסה");
    await box.press("Enter");
    await expect.poll(() => new URL(page.url()).searchParams.get("q")).toBe("סל כביסה");
    expect(new URL(page.url()).searchParams.get("subcategory")).toBeNull();
  });

  test("the needs home's store chips recount every need and follow it in (D66)", async ({
    page,
  }) => {
    test.setTimeout(90_000);
    await signIn(page, `r3-stores-${Date.now()}@example.com`);
    await createDraftList(page, "נועה ואור");
    await page.getByRole("link", { name: "להוסיף פריט" }).click();

    const stores = page.getByTestId("needs-stores");
    await expect(stores.getByRole("button")).toHaveText([
      "הכול",
      "שילב",
      "מוצצים",
      "עגליס",
      "בייבי סטאר",
    ]);
    const strollers = page.locator("[data-testid='need-row'][data-need='strollers']");
    const every = await readLastNumber(strollers);

    await stores.getByRole("button", { name: "מוצצים" }).click();
    await expect(stores.getByRole("button", { name: "מוצצים" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect.poll(() => readLastNumber(strollers)).toBeLessThan(every);
    await expect(page.getByTestId("needs-home")).toBeVisible();

    await strollers.click();
    await expect
      .poll(() => new URL(page.url()).searchParams.get("subcategory"))
      .toBe("strollers");
    expect(new URL(page.url()).searchParams.getAll("chain")).toEqual(["motsetsim"]);

    await page.goto("/editor/add?chain=motsetsim");
    await stores.getByRole("button", { name: "הכול" }).click();
    await expect.poll(() => readLastNumber(strollers)).toBe(every);
  });
});

async function readTotal(locator) {
  return readLastNumber(locator);
}

async function readLastNumber(locator) {
  const text = await locator.evaluate((node) => {
    const label = node.closest("label");
    return (label ?? node).innerText;
  });
  const matches = text.match(/[\d,]+/g);
  if (!matches) throw new Error(`no number in ${text}`);
  return Number(matches[matches.length - 1].replaceAll(",", ""));
}
