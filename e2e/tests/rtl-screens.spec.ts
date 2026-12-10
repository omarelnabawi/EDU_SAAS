import { expect, test } from "@playwright/test";

// 002 SC-008 aid: every admin screen is RTL and has no horizontal overflow at
// phone and desktop widths. Screenshots go to /out/shots for a human review.

const PAGES = [
  ["admin-home", "/admin"],
  ["admin-students", "/admin/students"],
  ["admin-transfers", "/admin/transfers"],
  ["admin-structure", "/admin/structure"],
  ["admin-reference", "/admin/reference"],
  ["admin-admins", "/admin/admins"],
  ["admin-audit", "/admin/audit"],
] as const;

test("admin screens are RTL without horizontal overflow", async ({ page }, info) => {
  await page.goto("/login");
  await page.getByLabel("البريد الإلكتروني").fill(process.env.ADMIN_EMAIL ?? "admin@example.com");
  await page.getByRole("button", { name: "دخول" }).click();
  await expect(page).toHaveURL(/\/admin$/);

  for (const [name, path] of PAGES) {
    await page.goto(path);
    await expect(page.locator(".admin-main h1")).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.dir)).toBe("rtl");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `${name} overflows horizontally by ${overflow}px`).toBeLessThanOrEqual(1);
    await page.screenshot({ path: `/out/shots/${info.project.name}-rtl-${name}.png`, fullPage: true });
  }
});
