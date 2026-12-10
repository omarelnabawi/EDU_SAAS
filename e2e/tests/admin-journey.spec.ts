import { expect, test, type Page } from "@playwright/test";

// 002 admin journey in a real browser (desktop + phone). Needs the first admin:
//   docker exec edu_saas-backend-1 python -m scripts.bootstrap_admin --email admin@example.com --dev

const ADMIN = process.env.ADMIN_EMAIL ?? "admin@example.com";
const STUDENT = process.env.STUDENT_EMAIL ?? "student@example.com";

async function login(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("البريد الإلكتروني").fill(email);
  await page.getByRole("button", { name: "دخول" }).click();
}

test("admin manages structure, copies a version and reviews enrollments", async ({ page }, info) => {
  await login(page, ADMIN);
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("heading", { name: "أهلًا بك في لوحة الإدارة" })).toBeVisible();

  // Curricula and versions.
  await page.getByRole("link", { name: "المناهج ونسخها" }).click();
  await expect(page.getByRole("heading", { name: "منهج وزارة التربية والتعليم" })).toBeVisible();
  await expect(page.getByText("مفعّلة").first()).toBeVisible();
  await page.screenshot({ path: `/out/shots/${info.project.name}-admin-1-structure.png`, fullPage: true });

  // Active version is read-only.
  await page.getByRole("link", { name: "عرض الهيكل" }).first().click();
  await expect(page.getByText("حرب أكتوبر 1973")).toBeVisible();
  await expect(page.getByText("للقراءة فقط")).toBeVisible();
  await expect(page.getByRole("button", { name: "+ درس" })).toHaveCount(0);

  // Copy to a new draft, which is editable.
  await page.goto("/admin/structure");
  await page.getByRole("button", { name: "نسخ", exact: true }).first().click();
  const label = `e2e-${info.project.name}-${Date.now()}`;
  await page.getByLabel("اسم النسخة الجديدة").fill(label);
  await page.getByRole("button", { name: "إنشاء النسخة" }).click();
  await expect(page.getByText("تم إنشاء مسودة جديدة من النسخة.")).toBeVisible();
  const row = page.getByRole("row", { name: new RegExp(label) });
  await row.getByRole("link", { name: "تعديل الهيكل" }).click();
  await expect(page.getByText("حرب أكتوبر 1973")).toBeVisible();
  await expect(page.getByRole("button", { name: "+ درس" }).first()).toBeVisible();
  await page.screenshot({ path: `/out/shots/${info.project.name}-admin-2-draft.png`, fullPage: true });

  // Students and enrollment history (no conversation content anywhere).
  await page.getByRole("link", { name: "الطلاب والتسجيل" }).click();
  await page.getByLabel("بحث").fill("student");
  await page.getByRole("button", { name: "بحث" }).click();
  await page.getByRole("link", { name: "التسجيلات" }).first().click();
  await expect(page.getByText("الصف الثالث الإعدادي · 2026/2027")).toBeVisible();
  await page.getByText(/السجل التاريخي/).first().click();
  await expect(page.getByText("ترحيل من النظام القديم").first()).toBeVisible();
  await page.screenshot({ path: `/out/shots/${info.project.name}-admin-3-student.png`, fullPage: true });

  // Audit log shows the copy.
  await page.getByRole("link", { name: "سجل العمليات" }).click();
  await expect(page.getByText("نسخ نسخة منهج").first()).toBeVisible();
});

test("a student cannot open the admin panel", async ({ page }) => {
  await login(page, STUDENT);
  await expect(page.getByRole("heading", { name: "دروسك المتاحة" })).toBeVisible();
  await page.goto("/admin");
  await expect(page.getByText("هذه الصفحة للمسؤولين فقط.")).toBeVisible();
});
