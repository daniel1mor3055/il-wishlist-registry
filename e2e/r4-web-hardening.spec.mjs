import { expect, test } from "@playwright/test";

/**
 * R4. Production hardening of the web process: a liveness route that does not
 * depend on the API, a Hebrew 404 for paths outside any segment, and a CSP
 * that reports before it ever enforces.
 */
test.describe("R4 web hardening", () => {
  test("/healthz answers 200 without touching the API", async ({ request }) => {
    const response = await request.get("/healthz");
    expect(response.status()).toBe(200);
    expect(await response.json()).toEqual({ ok: true });
  });

  test("an unknown path is a Hebrew not-found with a way home", async ({ page }) => {
    const response = await page.goto("/no-such-page");
    expect(response?.status()).toBe(404);
    await expect(page.getByRole("heading", { level: 1, name: "הדף הזה לא קיים" })).toBeVisible();
    await expect(page.getByRole("link", { name: "לדף הבית" })).toHaveAttribute("href", "/");
  });

  test("the CSP is report-only, never enforced", async ({ request }) => {
    const response = await request.get("/healthz");
    const headers = response.headers();
    expect(headers["content-security-policy-report-only"]).toContain("frame-ancestors 'none'");
    expect(headers["content-security-policy"]).toBeUndefined();
  });
});
