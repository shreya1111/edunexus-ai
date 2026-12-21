import {
  test,
  expect,
  type Page,
  type APIRequestContext,
} from "@playwright/test";
import { readFileSync } from "node:fs";

const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
async function course(request: APIRequestContext, count = 1) {
  const headers: Record<string, string> = { "X-Requested-With": "EduNexus" };
  async function post(path: string, data?: object) {
    const r = await request.post("/api/" + path, { headers, data });
    expect(r.ok()).toBeTruthy();
    return r.json();
  }
  const user = await post("auth/login", {
    email: "instructor@demo.test",
    password: "LearnHere!24",
  });
  expect(user.provider).toBe("demo");
  headers["X-CSRF"] = user.csrf;
  const id = (await post("courses", { title: "Practice workshop" })).id;
  const materials = [];
  for (let n = 1; n <= count; n++) {
    const r = await request.post("/api/courses/" + id + "/materials", {
      headers,
      multipart: {
        file: {
          name: "Audio " + n + ".docx",
          mimeType: "application/octet-stream",
          buffer: readFileSync("../fixtures/Sampling.docx"),
        },
      },
    });
    expect(r.ok()).toBeTruthy();
    materials.push((await r.json()).id);
  }
  const quiz = (
    await post("courses/" + id + "/quizzes", {
      title: "Practice quiz",
      minutes: 1,
    })
  ).id;
  return { id, materials, quiz, post };
}
async function begin(p: Page, request: APIRequestContext) {
  const { id, materials, quiz, post } = await course(request);
  await post("quizzes/" + quiz + "/generate", {
    materials,
    difficulty: "Easy",
    count: 3,
  });
  const items = (
    await (await request.get("/api/quizzes/" + quiz + "/studio")).json()
  ).questions;
  for (const q of items)
    await post("questions/" + q.id + "/approve", { revision: q.revision });
  await post("quizzes/" + quiz + "/publish", {
    revisions: items.map((q: { revision: string }) => q.revision),
  });
  await post("courses/" + id + "/publish");
  const headers: Record<string, string> = { "X-Requested-With": "EduNexus" };
  headers["X-CSRF"] = (
    await (
      await p.request.post("/api/auth/signup", {
        headers,
        data: {
          email: "recovery" + Date.now() + "@demo.test",
          password: "Practice!24",
        },
      })
    ).json()
  ).csrf;
  await p.request.post("/api/courses/" + id + "/enrol", { headers });
  await p.goto("/#/course/" + id);
  await button(p, "Start quiz").click();
  await button(p, "Begin attempt").click();
  await expect(p.getByRole("timer")).toBeVisible();
}
test("Failed selections survive other saves, rapid changes, reconnect and submit", async ({
  page: p,
  request,
}) => {
  await begin(p, request);
  const radios = p.getByRole("radio");
  let failed = "",
    calls = 0;
  await p.route("**/answers/*", async (r) => {
    failed ||= r.request().url();
    if (r.request().url() === failed) {
      calls++;
      await r.fulfill({ status: 503, json: { detail: "Interrupted" } });
    } else await r.continue();
  });
  await radios.first().check();
  await expect(p.getByText(/Unsaved questions/)).toBeVisible();
  expect(calls).toBe(3);
  await button(p, "Next").click();
  await radios.last().check();
  await expect(p.getByText("Answer saved")).toBeVisible();
  await expect(p.getByText(/Unsaved questions/)).toBeVisible();
  await button(p, "Previous").click();
  await expect(radios.first()).toBeChecked();
  p.once("dialog", (d) => d.dismiss());
  await p.getByRole("link", { name: "Leave and resume" }).click();
  await expect(button(p, "Retry unsaved answers")).toBeVisible();
  await p.unroute("**/answers/*");
  await button(p, "Retry unsaved answers").click();
  await expect(p.getByText("Answer saved")).toBeVisible();
  await p.route("**/answers/*", async (r) => {
    await new Promise((resolve) => setTimeout(resolve, 300));
    await r.continue();
  });
  await radios.nth(1).check();
  await radios.nth(2).check();
  await radios.nth(3).check();
  await expect(p.getByText("Answer saved")).toBeVisible();
  await p.reload();
  await expect(radios.last()).toBeChecked();
  await p.context().setOffline(true);
  await radios.first().check();
  await expect(p.getByText(/Unsaved questions/)).toBeVisible();
  await p.context().setOffline(false);
  await expect(p.getByText("Answer saved")).toBeVisible();
  await p.reload();
  await expect(radios.first()).toBeChecked();
  await p.unroute("**/answers/*");
  await p.route("**/answers/*", (r) => r.abort());
  await radios.last().check();
  await expect(p.getByText(/Unsaved questions/)).toBeVisible();
  await button(p, "Submit quiz").click();
  await button(p, "Submit saved answers only").click();
  await expect(p.getByText("Quiz submitted")).toBeVisible();
});

test("13 lessons, selection limits and stale instructor tab", async ({
  page: p,
}) => {
  const { id, quiz } = await course(p.request, 13);
  await p.goto("/#/course/" + id + "/studio/" + quiz);
  const boxes = p.getByRole("checkbox");
  await expect(boxes).toHaveCount(13);
  await expect(p.getByText(/12 of 12 selected/)).toBeVisible();
  await expect(boxes.last()).toBeDisabled();
  await boxes.first().click();
  await boxes.last().click();
  for (let n = 1; n <= 12; n++) await boxes.nth(n).click();
  await expect(button(p, "Generate demo drafts")).toBeDisabled();
  await boxes.first().click();
  await button(p, "Generate demo drafts").click();
  await expect(button(p, "Approve")).toBeEnabled();
  const tab = await p.context().newPage();
  await tab.goto(p.url());
  await expect(button(tab, "Regenerate")).toBeEnabled();
  await p
    .getByLabel("Question", { exact: true })
    .fill(
      "What fraction of the sampling rate gives twice the Nyquist frequency?",
    );
  await button(p, "Save revision").click();
  await expect(p.getByText(/Use the original/)).toBeVisible();
  await expect(button(p, "Approve")).toHaveCount(0);
  await button(tab, "Regenerate").click();
  await button(tab, "Refresh drafts").click();
  await expect(tab.getByText(/Use the original/)).toBeVisible();
});

test("Expiry during an outage preserves only confirmed answers", async ({
  page: p,
  request,
  browserName,
}) => {
  test.setTimeout(100000);
  await begin(p, request);
  const correct = p
    .getByRole("radio", { name: /half|24 kHz|Aliasing/i })
    .first();
  await correct.check();
  await expect(p.getByText("Answer saved")).toBeVisible();
  await button(p, "Next").click();
  await p.context().setOffline(true);
  await correct.check();
  await expect(p.getByText(/Unsaved questions/)).toBeVisible();
  if (browserName === "chromium")
    await p.screenshot({
      path: "../docs/screenshots/outage.png",
      fullPage: true,
    });
  await expect(p.getByText("Checking submission")).toBeVisible({
    timeout: 70000,
  });
  await p.context().setOffline(false);
  await expect(p.getByText("1 / 3")).toBeVisible();
  await p.reload();
  await expect(p.getByText("1 / 3")).toBeVisible();
});
