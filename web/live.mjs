// Explicit, synthetic-only local exercise. Never run by npm test.
import { chromium, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
if (process.env.RUN_LIVE_TESTS !== "1")
  throw Error("Set RUN_LIVE_TESTS=1 for live verification.");
const port = Number(process.env.LIVE_PORT || 8094);
if (!Number.isInteger(port) || port < 1 || port > 65535)
  throw Error("Invalid local API port");
const baseURL = "http://127.0.0.1:" + port;
const fixtures = ["Routing.pdf", "Scheduling.docx", "NormalForms.doc"];
const files =
  process.argv.length > 2 ? [...new Set(process.argv.slice(2))] : fixtures;
if (!files.every((name) => fixtures.includes(name)))
  throw Error("Use only the named synthetic fixtures");
const browser = await chromium.launch();
const button = (p, name) => p.getByRole("button", { name, exact: true });
async function login(role) {
  const p = await browser.newPage({
    baseURL,
    viewport: { width: 1440, height: 1000 },
  });
  await p.goto("/");
  await p.getByLabel("Email address").fill(role + "@demo.test");
  await p.getByLabel("Password").fill("LearnHere!24");
  await button(p, "Sign in").click();
  await expect(button(p, "Sign out")).toBeVisible();
  return p;
}
try {
  const i = await login("instructor");
  const me = await (await i.request.get("/api/me")).json();
  expect(me.provider).toBe("gemini");
  const headers = { "X-Requested-With": "EduNexus", "X-CSRF": me.csrf };
  async function post(url, data) {
    const res = await i.request.post("/api/" + url, { data, headers });
    expect(res.ok()).toBeTruthy();
    return (await res.json()).id;
  }

  let passed = 0;
  for (const file of files) {
    try {
      const suffix =
        file === "Scheduling.docx"
          ? ""
          : "-" + file.split(".")[0].toLowerCase();
      const title = "Workshop · " + file.split(".")[0];
      const id = await post("courses", { title });
      const upload = await i.request.post("/api/courses/" + id + "/materials", {
        headers,
        multipart: {
          file: {
            name: file,
            mimeType: "application/octet-stream",
            buffer: readFileSync("../fixtures/" + file),
          },
        },
      });
      expect(upload.ok()).toBeTruthy();
      const material = (await upload.json()).id;
      const passages = await (
        await i.request.get("/api/materials/" + material + "/passages")
      ).json();
      expect(passages.length).toBeGreaterThan(0);
      console.log(file, "extracted", passages.length, "passages");
      const quiz = await post("courses/" + id + "/quizzes", {
        title: "Knowledge check",
        minutes: 3,
      });
      const url = "/#/course/" + id + "/studio/" + quiz;
      await i.goto(url);
      await expect(i.getByText(file, { exact: false }).first()).toBeVisible();
      await i.getByLabel("Questions", { exact: true }).fill("2");
      const result = i.waitForResponse((r) => r.url().endsWith("/generate"), {
        timeout: 245000,
      });
      await button(i, "Generate with Gemini").click();
      const response = await result;
      const data = await response.json();
      console.log(
        file,
        "requested 2",
        response.status(),
        data.detail ??
          "generated " + data.generated + " accepted " + data.ids.length,
      );
      if (!response.ok()) {
        process.exitCode = 1;
        continue;
      }
      const items = (
        await (await i.request.get("/api/quizzes/" + quiz + "/studio")).json()
      ).questions;
      expect(items.length).toBeGreaterThan(0);
      expect(items.map((q) => q.id)).toEqual(data.ids);
      for (const q of items) {
        expect(passages).toContainEqual({
          location: q.location,
          text: q.passage,
        });
        expect(q.source).toBe(file);
        expect(q.passage).toContain(q.quote);
        expect(q.verification).toBe("gemini");
        expect(q.stem + " " + q.explanation).not.toMatch(/pineapple/i);
        const answer = q.options.find((o) => o.id === q.correctOptionId).text;
        console.log(q.location, q.stem, answer, q.quote, q.explanation);
        expect(q.quote.toLowerCase()).toContain(answer.toLowerCase());
      }
      const original = items[0];
      const answer = original.options.find(
        (o) => o.id === original.correctOptionId,
      ).text;
      await expect(i.locator("aside mark")).toBeVisible();
      const stem = i.getByLabel("Question", { exact: true });
      // Remove a redundant attribution instead of stacking two introductions.
      const shorter = original.stem.replace(
        /^According to [^,]+,\s+(?=what |which |when |how |where )/i,
        "",
      );
      const edited =
        shorter === original.stem
          ? original.stem + " Select one answer."
          : shorter[0].toUpperCase() + shorter.slice(1);
      await stem.fill(edited);
      await button(i, "Save revision").click();
      await expect(i.getByText(/Revision saved/)).toBeVisible({
        timeout: 105000,
      });
      const saved = (
        await (await i.request.get("/api/quizzes/" + quiz + "/studio")).json()
      ).questions[0];
      expect(saved.revision).not.toBe(original.revision);
      expect(saved.stem).toBe(edited);
      expect(saved.approved).toBe(false);
      expect(saved.verification, saved.feedback).toBe("gemini");
      await expect(button(i, "Approve")).toBeEnabled();
      await i.screenshot({
        path: "../docs/screenshots/live-review" + suffix + ".png",
        fullPage: true,
      });
      await button(i, "Approve").click();
      await button(i, "Publish approved (1)").click();
      await expect(i.getByText(/Quiz published/)).toBeVisible();
      await i.getByRole("link", { name: title }).click();
      await button(i, "Publish course").click();
      await expect(i.getByText(/Course published/)).toBeVisible();
      const s = await login("student");
      const row = s
        .getByRole("article")
        .filter({ has: s.getByRole("heading", { name: title, exact: true }) });
      await button(row, "Enrol").first().click();
      await expect(s.getByRole("heading", { name: title })).toBeVisible();
      await button(s, "Mark complete").click();
      await expect(s.getByText("1 of 2 complete")).toBeVisible();
      await button(s, "Start quiz").click();
      const start = s.waitForResponse((r) => r.url().endsWith("/attempts"));
      await button(s, "Begin attempt").click();
      const attempt = await (await start).json();
      expect(JSON.stringify(attempt)).not.toMatch(
        /"(key|correctOptionId|quote|explanation|revision|verification|approved|score|feedback|chunkId|evidence)"/,
      );
      expect(attempt.questions).toHaveLength(1);
      expect(attempt.questions[0].stem).toBe(edited);
      const index = attempt.questions[0].options.findIndex(
        (o) => o.text === answer,
      );
      expect(index).toBeGreaterThanOrEqual(0);
      const choice = s.getByRole("radio");
      await choice.nth(index).check();
      await expect(s.getByText("Answer saved")).toBeVisible();
      const order = await choice.count();
      const before = await s.locator("fieldset").innerText();
      await s.reload();
      await expect(choice).toHaveCount(order);
      expect(await s.locator("fieldset").innerText()).toBe(before);
      await expect(s.locator("input:checked")).toHaveCount(1);
      await expect(choice.nth(index)).toBeChecked();
      await button(s, "Submit quiz").click();
      await button(s, "Submit answers").click();
      await expect(s.getByText("1 / 1")).toBeVisible();
      await expect(s.getByText("2 of 2 complete")).toBeVisible();
      await button(s, "Sign out").click();
      await expect(button(s, "Sign in")).toBeVisible();
      const again = await login("student");
      await again.goto("/#/course/" + id);
      await expect(again.getByText("Score 1 / 1")).toBeVisible();
      await expect(again.getByText("2 of 2 complete")).toBeVisible();
      await again.screenshot({
        path: "../docs/screenshots/live-progress" + suffix + ".png",
        fullPage: true,
      });
      console.log("Live walkthrough passed", title, "score 1/1, progress 2/2");
      passed++;
      await s.context().close();
      await again.context().close();
    } catch (error) {
      console.error(file, "walkthrough failed", error.message);
      process.exitCode = 1;
    }
  }
  expect(passed).toBe(files.length);
} finally {
  await browser.close();
}
