import {
  test,
  expect,
  chromium,
  type Locator,
  type Page,
} from "@playwright/test";
import { resolve } from "node:path";
async function tab(p: Page, l: Locator) {
  await expect(l).toBeVisible();
  for (let i = 0; i < 90; i++) {
    if (await l.evaluate((e) => document.activeElement === e)) return;
    await p.keyboard.press("Tab");
  }
  await expect(l).toBeFocused();
}
test("Keyboard only at actual 200% zoom", async ({ browserName, baseURL }) => {
  test.skip(browserName !== "chromium", "Chromium zoom extension");
  const ext = resolve("tests/zoom");
  const context = await chromium.launchPersistentContext("", {
    channel: "chromium",
    args: [
      "--disable-extensions-except=" + ext,
      "--load-extension=" + ext,
      "--window-size=1440,1000",
      "--force-device-scale-factor=1",
    ],
    viewport: null,
  });
  try {
    const p = context.pages()[0];
    const k = p.keyboard;
    const b = (name: string) =>
      p.getByRole("button", { name, exact: true }).first();
    async function hit(l: Locator) {
      await tab(p, l);
      await k.press("Enter");
    }
    async function press(name: string) {
      await hit(b(name));
    }
    await p.goto(baseURL!);
    const initial = await p.evaluate(() => innerWidth);
    const worker =
      context.serviceWorkers()[0] ||
      (await context.waitForEvent("serviceworker"));
    await worker.evaluate(
      "chrome.tabs.query({active:true}).then(tabs=>chrome.tabs.setZoom(tabs[0].id,2))",
    );
    await expect.poll(() => p.evaluate(() => devicePixelRatio)).toBe(2);
    await expect
      .poll(() => p.evaluate(() => innerWidth))
      .toBe(Math.round(initial / 2));
    await press("Instructor");
    await press("New course");
    await tab(p, p.getByLabel("Course title"));
    await k.type("Digital audio workshop");
    await press("Create course");
    const upload = p.getByLabel("Upload lesson");
    await expect(p.getByRole("dialog")).toHaveCount(0);
    await tab(p, upload);
    const chooser = p.waitForEvent("filechooser");
    await upload.press("Space");
    await (await chooser).setFiles("../fixtures/Sampling.docx");
    await expect(p.getByText("Lesson ready for review.")).toBeVisible();
    await press("New quiz");
    await tab(p, p.getByLabel("Quiz title"));
    await k.type("Recording quiz");
    await press("Open review studio");
    await press("Generate demo drafts");
    const stem = p.getByLabel("Question", { exact: true });
    await tab(p, stem);
    await k.press("End");
    await k.type(" (sampling)");
    await hit(p.getByRole("button", { name: /What is the Nyquist/ }));
    await hit(p.getByRole("button", { name: /Unsaved/ }));
    await expect(stem).toHaveValue(/sampling\)$/);
    await press("Save revision");
    await expect(p.getByText(/Revision saved/)).toBeVisible();
    await press("Sampling.docx / Paragraph 3");
    await expect(p.locator("dialog mark")).toBeVisible();
    await k.press("Escape");
    await expect(b("Sampling.docx / Paragraph 3")).toBeFocused();
    await press("Approve");
    await expect(b("Publish approved (1)")).toBeEnabled();
    await press("Publish approved (1)");
    await expect(p.getByText(/Quiz published/)).toBeVisible();
    await hit(p.getByRole("link", { name: "Digital audio workshop" }));
    await press("Publish course");
    await expect(
      p.getByText("Course published in the catalogue."),
    ).toBeVisible();
    await press("Sign out");
    await press("Student");
    await press("Enrol");
    await expect(p.getByText("Sampling and Nyquist frequency")).toBeVisible();
    await press("Mark complete");
    await expect(p.getByText("Lesson complete")).toBeVisible();
    await press("Start quiz");
    await press("Begin attempt");
    await tab(p, p.getByRole("radio").first());
    await k.press("Space");
    await expect(p.getByText("Answer saved")).toBeVisible();
    await press("Submit quiz");
    await press("Submit answers");
    await expect(p.getByText("2 of 2 complete")).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(Math.ceil(initial / 2));
  } finally {
    await context.close();
  }
});
test("Loading, offline, empty and invalid credentials", async ({ page: p }) => {
  await p.route("**/api/me", async (route) => {
    await new Promise((r) => setTimeout(r, 350));
    await route.continue();
  });
  await p.goto("/");
  await expect(p.getByText("Loading…")).toBeVisible();
  await p.getByLabel("Email address").fill("someone@example.test");
  await p.getByLabel("Password", { exact: false }).fill("somewrongpassword");
  await p.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(p.getByText("Check your email and password.")).toBeVisible();
  await p.getByRole("button", { name: "Create an account" }).click();
  await p
    .getByLabel("Email address")
    .fill("learner" + Date.now() + "@example.test");
  await p.getByRole("button", { name: "Create student account" }).click();
  await p.getByRole("link", { name: "My learning" }).first().click();
  await expect(p.getByText("No courses yet")).toBeVisible();
  await p.context().setOffline(true);
  await expect(p.getByText(/Offline\. Reconnect/)).toBeVisible();
  await p.context().setOffline(false);
  await expect(p.getByText(/Offline\. Reconnect/)).not.toBeVisible();
});
