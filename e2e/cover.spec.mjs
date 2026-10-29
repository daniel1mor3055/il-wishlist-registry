import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";
import { createDraftList, ownerSlug, signIn } from "./editor.mjs";

/**
 * D64. The couple uploads a photo, drags it inside the guest arch, and the
 * guest hero reads that upload from this origin.
 */
const coverFixture = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../apps/web/public/cover-default.jpg",
);

test("an uploaded cover survives placement and shows on the guest hero", async ({ page }) => {
  const email = `cover-${Date.now()}@example.com`;
  await signIn(page, email);
  await createDraftList(page, "נועה ותמונה");
  await page.getByRole("button", { name: "לפרסם את הרשימה" }).click();
  await expect(page.getByText("הרשימה פורסמה")).toBeVisible();

  await page.goto("/editor/story");
  await page.locator("input[type=file]").setInputFiles(coverFixture);

  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible({ timeout: 20_000 });
  const stage = dialog.getByTestId("cover-positioner");
  await stage.scrollIntoViewIfNeeded();
  const box = await stage.boundingBox();
  if (!box) throw new Error("cover positioner has no box");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 36, box.y + box.height / 2 + 28, { steps: 8 });
  await page.mouse.up();
  await dialog.getByRole("button", { name: "לשמור" }).click();
  await expect(dialog).toHaveCount(0);

  const slug = await ownerSlug(page);
  await page.goto(`/r/${slug}`);
  await expect(page.getByTestId("cover-photo")).toHaveAttribute("src", /\/cover\?v=/);
});
