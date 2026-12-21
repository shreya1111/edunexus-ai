import { test, expect, type Page } from "@playwright/test";
const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
async function keyboard(p: Page, name: string) {
  const b = button(p, name);
  for (let j = 0; j < 50; j++) {
    if (await b.evaluate((e) => document.activeElement === e)) break;
    await p.keyboard.press("Tab");
  }
  await expect(b).toBeFocused();
  await p.keyboard.press("Enter");
}
for (const width of [1440, 768, 390]) {
  test(
    "Author and learn " + width,
    async ({ browser, browserName, baseURL }) => {
      const viewport = { width, height: width === 390 ? 844 : 980 };
      const i = await browser.newPage({ viewport, baseURL }),
        s = await browser.newPage({ viewport, baseURL });
      const errors: string[] = [];
      for (const p of [i, s]) p.on("pageerror", (e) => errors.push(e.message));
      async function shot(p: Page, name: string) {
        await p.evaluate(() => document.fonts.ready);
        expect(
          await p.evaluate(() => document.documentElement.scrollWidth),
        ).toBeLessThanOrEqual(width);
        if (browserName === "chromium") {
          await p.screenshot({
            path: "../docs/screenshots/" + name + "-" + width + ".png",
            fullPage: name !== "review" || width === 1440,
            animations: "disabled",
          });
        }
      }
      await i.goto("/");
      await expect(button(i, "Instructor")).toBeVisible();
      if (width === 1440) await shot(i, "signin");
      await keyboard(i, "Instructor");
      await keyboard(i, "New course");
      await i.getByLabel("Course title").fill("Signals and systems");
      await i
        .getByLabel("Description")
        .fill(
          "Explore how sampling rate determines the frequencies a digital recording can capture.",
        );
      await keyboard(i, "Create course");
      await i
        .getByLabel("Upload lesson")
        .setInputFiles("../fixtures/Sampling.docx");
      await expect(i.getByText("Lesson ready for review.")).toBeVisible();
      await shot(i, "upload");
      await button(i, "New quiz").click();
      await i.getByLabel("Quiz title").fill("Sampling fundamentals");
      await keyboard(i, "Open review studio");
      await expect(button(i, "Generate demo drafts")).toBeEnabled();
      await shot(i, "generation");
      if (width === 1440) {
        await i.route(
          "**/generate",
          (route) =>
            route.fulfill({
              status: 503,
              json: { detail: "Service unavailable" },
            }),
          { times: 1 },
        );
        await button(i, "Generate demo drafts").click();
        await button(i, "Retry generation once").click();
      } else await button(i, "Generate demo drafts").click();
      const source = button(i, "Sampling.docx / Paragraph 3");
      await expect(source).toBeVisible();
      await i
        .getByLabel("Question", { exact: true })
        .fill(
          "How large is the Nyquist frequency as a fraction of the sampling rate?",
        );
      await button(i, "Save revision").click();
      await expect(
        i.getByText("Revision saved. Check the source again."),
      ).toBeVisible();
      if (width < 1024) {
        await source.focus();
        await i.keyboard.press("Enter");
        await expect(i.locator("dialog mark")).toBeVisible();
        await shot(i, "review");
        await i.keyboard.press("Escape");
        await expect(source).toBeFocused();
      } else {
        await source.click();
        await expect(button(i, "Show source")).toBeVisible();
        await source.click();
        await expect(i.locator("aside mark")).toBeVisible();
        await shot(i, "review");
      }
      for (let j = 0; j < 3; j++) {
        if (j > 0)
          await i
            .getByRole("button", {
              name: j === 1 ? /What is the Nyquist/ : /Which effect/,
            })
            .click();
        await button(i, "Approve").click();
        await expect(
          button(i, "Publish approved (" + (j + 1) + ")"),
        ).toBeEnabled();
      }
      await button(i, "Publish approved (3)").click();
      await expect(i.getByText(/Quiz published/)).toBeVisible();
      await i.getByRole("link", { name: "Signals and systems" }).click();
      await button(i, "Publish course").click();
      await expect(
        i.getByText("Course published in the catalogue."),
      ).toBeVisible();
      await s.goto("/");
      await keyboard(s, "Student");
      await button(s, "Enrol").first().click();
      await expect(s.getByText("Sampling and Nyquist frequency")).toBeVisible();
      await shot(s, "reader");
      await button(s, "Mark complete").click();
      await expect(s.getByText("1 of 2 complete")).toBeVisible();
      await button(s, "Start quiz").click();
      const network: string[] = [];
      s.on("response", async (res) => {
        if (res.url().includes("/api/") && res.ok())
          network.push(await res.text().catch(() => ""));
      });
      await keyboard(s, "Begin attempt");
      await expect(s.getByRole("timer")).toBeVisible();
      const before = await s.locator("fieldset").innerText();
      await s.clock.setFixedTime(new Date("2041-01-01"));
      await shot(s, "attempt");
      for (let j = 0; j < 3; j++) {
        const answer = s
          .getByRole("radio", { name: /half|24 kHz|Aliasing/i })
          .first();
        await answer.check();
        await expect(s.getByText("Answer saved")).toBeVisible();
        if (j === 0) {
          await s.reload();
          await expect(s.getByRole("timer")).toBeVisible();
          expect(await s.locator("fieldset").innerText()).toBe(before);
          await expect(answer).toBeChecked();
          expect(network.join("")).not.toMatch(
            /"(key|quote|correctOptionId|explanation|revision|approved|verification|evidence|feedback|chunkId|score)"/,
          );
        }
        if (j < 2) await button(s, "Next").click();
      }
      await button(s, "Submit quiz").click();
      await keyboard(s, "Submit answers");
      await expect(s.getByText("3 / 3")).toBeVisible();
      await expect(s.getByText("2 of 2 complete")).toBeVisible();
      await expect(s.getByRole("link", { name: "Return to course" })).toHaveCSS(
        "color",
        "rgb(255, 254, 250)",
      );
      await shot(s, "result");
      await button(s, "Sign out").click();
      await button(s, "Student").click();
      await s.getByRole("link", { name: "My learning" }).first().click();
      await s.getByRole("link", { name: "Open course" }).first().click();
      await expect(s.getByText("Score 3 / 3")).toBeVisible();
      await expect(s.getByText("2 of 2 complete")).toBeVisible();
      expect(errors).toEqual([]);
      await i.close();
      await s.close();
    },
  );
}
