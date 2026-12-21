# Recruiter walkthrough in two to three minutes

Start with the [setup commands](../README.md). Use two browser contexts, such as a regular window for the instructor and a private window for the student. These sample accounts share a database. All fixtures were written for this exercise.

For a live demonstration, use [Scheduling.docx](../fixtures/Scheduling.docx), request two questions in Gemini mode and sign in manually. Inspect paragraph 3 for the eight-millisecond time slice and paragraph 2 for round robin scheduling. Wording and coverage vary. Add “According to the lesson, ” before the question, save it, wait for the check and approve only after reading the evidence. Publish one verified question. Follow the student steps below, using the actual lesson. [Live review](screenshots/live-review.png) and [saved progress](screenshots/live-progress.png) show the completed run. If Gemini is unavailable, announce the switch and start the following offline example separately.

## Offline demonstration

1. Choose **Instructor**. Create a course called “Audio recording basics” and upload [Sampling.docx](../fixtures/Sampling.docx). The lesson link downloads the original. The PDF and legacy DOC contain the same material.
2. Choose **New quiz**. Enter “Sampling fundamentals” and a duration of ten minutes. Select the lesson, request three medium questions and choose **Generate demo drafts**. Only the offline example provider is used in this mode.
3. Select a question and its paragraph reference. Compare the answer to the highlighted sentence. On a phone close the sheet with Escape or **Close source**. Change the first question to “How large is the Nyquist frequency as a fraction of the sampling rate?” Save the revision, check the fixture and approve it. For a negative example, inserting “twice” before “the Nyquist frequency” in the original question blocks approval. Editing again clears that approval. Review and approve two more, then **Publish approved (3)**.
4. Follow the course link above the quiz and **Publish course**. In the second window choose **Student**. Enrol in Audio recording basics and mark the lesson complete. Progress is now 1 of 2.
5. Start the quiz, confirm and choose one answer. Wait for **Answer saved**. Reload. The selected answer, order and original deadline survive. The three answers for this fixture are half, 24 kHz and aliasing. Their positions vary. Submit and confirm. A submission with any score completes the second item.
6. Sign out and back in as the student. Open **My learning**, then the course and **View result**. In the instructor window publish a different revision to see how the first result remains intact.

For an expiry demonstration, create another quiz with a one-minute duration. Answer one question, wait for the save, close the window and return after the deadline. The server records the saved answers. Start a different quiz or sign up as another student for another attempt.

## Live PDF and legacy Word examples

- [Routing.pdf](../fixtures/Routing.pdf) names the next hops for the science lab and library on page 1. Compare [the answer during review](screenshots/live-review-routing.png) with [the student's saved result](screenshots/live-progress-routing.png).
- [NormalForms.doc](../fixtures/NormalForms.doc) uses an accession number as a primary key. Inspect [paragraph 2 in the editor](screenshots/live-review-normalforms.png) and [the saved result](screenshots/live-progress-normalforms.png). This run produced one supported question from a maximum of two.

## Screenshots

| Stage | Desktop | Tablet | Phone |
|---|---|---|---|
| Lesson upload | [1440](screenshots/upload-1440.png) | [768](screenshots/upload-768.png) | [390](screenshots/upload-390.png) |
| Generation settings | [1440](screenshots/generation-1440.png) | [768](screenshots/generation-768.png) | [390](screenshots/generation-390.png) |
| Source review | [1440](screenshots/review-1440.png) | [768](screenshots/review-768.png) | [390](screenshots/review-390.png) |
| Course reader | [1440](screenshots/reader-1440.png) | [768](screenshots/reader-768.png) | [390](screenshots/reader-390.png) |
| Timed attempt | [1440](screenshots/attempt-1440.png) | [768](screenshots/attempt-768.png) | [390](screenshots/attempt-390.png) |
| Results | [1440](screenshots/result-1440.png) | [768](screenshots/result-768.png) | [390](screenshots/result-390.png) |

[Interrupted answer save](screenshots/outage.png) shows the pending recovery path. Wait for a confirmed save before refreshing. An unsaved selection stays in memory in this tab only.
