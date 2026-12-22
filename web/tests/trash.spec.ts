import { expect, test } from "@playwright/test";

test("instructors can cancel, delete and restore a course and quiz", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const title = "Practice " + Date.now();
  const quiz = "Self check " + Date.now();
  await page.goto("/");
  await click("Instructor");
  await click("New course");
  await page.getByLabel("Course title").fill(title);
  await click("Create course");
  await page
    .getByLabel("Upload lesson")
    .setInputFiles("../fixtures/Routing.pdf");
  await expect(page.getByText("Lesson ready for review.")).toBeVisible();
  await click("New quiz");
  await page.getByLabel("Quiz title").fill(quiz);
  await click("Open review studio");
  await click("Delete quiz");
  await click("Cancel");
  await expect(page.getByRole("heading", { name: quiz })).toBeVisible();
  await click("Delete quiz");
  await click("Move to Trash");
  await expect(page.getByText("Quizzes (0)")).toBeVisible();
  await click("Delete course");
  await click("Move to Trash");
  await expect(page.getByRole("heading", { name: "My courses" })).toBeVisible();
  await expect(page.getByRole("heading", { name: title })).toHaveCount(0);
  await click("Trash");
  const trash = page.getByRole("dialog");
  await expect(trash.getByText(quiz)).toHaveCount(0);
  for (const label of [title, quiz]) {
    const item = trash.getByRole("article").filter({ hasText: label });
    await item.getByRole("button", { name: "Restore" }).click();
    await expect(trash.getByText("Restored “" + label + "”.")).toBeVisible();
  }
  await page.keyboard.press("Escape");
  const course = page.getByRole("article").filter({ hasText: title });
  await expect(
    course.getByRole("button", { name: /Delete course/ }),
  ).toBeVisible();
  await course.getByRole("link", { name: "Manage" }).click();
  await expect(page.getByText(quiz)).toBeVisible();
  await expect(page.getByRole("button", { name: /Delete quiz/ })).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
