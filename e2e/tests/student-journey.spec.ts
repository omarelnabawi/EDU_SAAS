import { expect, test, type Page } from "@playwright/test";

// 001 T066 / T057: the student journey in a real browser, desktop and phone.
// Works with the offline mock tutor or a real model: assertions only use
// facts from the approved lesson and the visible grounding labels.

const STUDENT = process.env.STUDENT_EMAIL ?? "student@example.com";

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel("البريد الإلكتروني").fill(STUDENT);
  await page.getByRole("button", { name: "دخول" }).click();
  await expect(page.getByRole("heading", { name: "دروسك المتاحة" })).toBeVisible();
}

async function ask(page: Page, text: string, expectedBubbles: number) {
  await page.getByPlaceholder("اكتب سؤالك عن الدرس هنا…").fill(text);
  await page.getByRole("button", { name: "أرسل" }).click();
  await expect(page.locator(".bubble-tutor:not(:has(.meta:text('مُعلّم يكتب…')))")).toHaveCount(
    expectedBubbles,
  );
  return page.locator(".bubble-tutor").last();
}

test("student learns, is redirected off-topic, and resumes the conversation", async ({
  page,
}, info) => {
  await login(page);
  await page.screenshot({ path: `/out/shots/${info.project.name}-1-lessons.png`, fullPage: true });

  await page.getByRole("link", { name: "افتح الدرس" }).first().click();
  await expect(page.getByRole("heading", { name: "حرب أكتوبر 1973" })).toBeVisible();

  await page.getByRole("button", { name: "ابدأ محادثة جديدة" }).click();
  await expect(page).toHaveURL(/\/conversations\//);
  const conversationUrl = page.url();

  const first = await ask(page, "متى عبرت القوات المصرية قناة السويس؟", 1);
  await expect(first).toContainText(/1973|السادس من أكتوبر/);
  await expect(first.locator(".badge")).toBeVisible();

  const offTopic = await ask(page, "ما هي عاصمة أستراليا؟", 2);
  await expect(offTopic.locator(".badge")).toHaveText("خارج نطاق الدرس");
  await page.screenshot({ path: `/out/shots/${info.project.name}-2-chat.png`, fullPage: true });

  // Leave, come back through the lesson page, and find the same 4 messages.
  await page.goto("/lessons");
  await page.getByRole("link", { name: "افتح الدرس" }).first().click();
  await page.goto(conversationUrl);
  await expect(page.locator(".bubble")).toHaveCount(4);
  await expect(page.locator(".bubble-student").first()).toContainText("قناة السويس");
  await page.screenshot({ path: `/out/shots/${info.project.name}-3-resumed.png`, fullPage: true });
});

test("lesson pages are protected without a login", async ({ page }) => {
  await page.goto("/lessons");
  await expect(page).toHaveURL(/\/login/);
});
