# Verification record · 21 December 2026

**Verified for submission.** All three synthetic formats completed a live instructor and student walkthrough with Gemini 3.5 Flash-Lite. PDF and legacy DOC passed the 23:30–23:34 IST rerun. DOCX passed earlier on the same date. No production deployment or external submission was made.

## Acceptance matrix

| Change and files | Regression check | Result |
|---|---|---|
| Mode, credential isolation and model selection in `auth.py`, `provider.py`, `studio.py`, Compose and the example environment | `test_configuration_and_production`, `test_no_fallback`, opt-in challenge, model metadata and browser login | Passed offline and with Gemini 3.5 Flash-Lite |
| Six Sampling examples, fixture download, difficulty, exhausted requests and preservation of approval in `demo.py`, Dockerfile and `studio.tsx` | `test_selection_and_coverage`, `test_mixed_course_and_unmatched_source`, `flow.spec.ts` | Passed |
| Real extraction, instructions in documents and course isolation in `fixtures.py`, `fixtures/`, `ingest.py` and `studio.py` | `test_extraction` for all three new files, `test_uploads`, `test_flow`, `test_mixed_course_and_unmatched_source` | Passed including real legacy conversion |
| Invalid provider output, timeout, quota, disabled tools and bounded recovery | `test_malformed_verification`, `test_second_review_filters`, `test_empty_or_malformed`, `test_no_fallback` and one injected 503 in the desktop flow | Passed with mocks and a real 503 recovery. Only the failed structured call retries once |
| Misleading “twice” edit, altered number, equivalent distractor, unrelated evidence | `test_local_semantics`, `test_review_binding`, `test_evidence`, two-tab browser regression and live challenge | Passed. Original lexical validator reproduced the false acceptance before the fix |
| Revision state, stale or unavailable verification, legacy drafts and immutable publication in `db.py`, `studio.py`, migration `2e001` | `test_review_binding`, `test_regenerate_reject_and_republish`, `test_flow` | Passed. A test caught missing legacy feedback and passed after correction |
| Passage budget, sensitive exclusions, redistribution and final fact in `context_selection.py` | `test_selection_and_coverage` with 100 long passages, unique end fact and short neighbours | Passed. The test inspects selected text independently of the model |
| 0, 1, 12 and 13 materials in `studio.py` and `studio.tsx` | `test_selection_and_coverage` and 13 actual uploads in `recovery.spec.ts` | Passed including disabled 13th checkbox, deselection and zero-selection guard |
| Short transactions and revision conflicts | `test_generation_concurrency` uses two sessions, a stalled provider, zero connections checked out, concurrent edit, rejection and competing replacement. Browser test opens two tabs | Passed. Stale data returned 409 before a second provider invocation and after a race |
| Saving, retry, rapid clicks, reconnect, navigation and explicit partial submit in `exam.tsx`, `data.ts` and `main.tsx` | `recovery.spec.ts` checks three attempts on transient failure, another successful question, manual retry, latest choice after reload, offline retry and final submission | Passed in three engines. Only server-confirmed answers survive refresh |
| Random order, private keys, expiry, partial grading and persistence in `assessment.py` | `test_shuffle`, `test_flow`, `test_regenerate_reject_and_republish`, `flow.spec.ts`, `recovery.spec.ts` | Passed. Controlled server time and actual one-minute offline expiry each retained one correct answer out of three. Duplicate submit returned the same grade |
| Scoped catalogue and My learning in `courses.py` | `test_catalogue_queries`, `test_flow` and browser score after login | Passed. Three statements for 1 and 21 owned courses, including two authentication reads. No detail arrays in summaries |
| Abuse controls and access checks in `auth.py`, `studio.py` | `test_limits`, `test_rate_routes`, `test_security`, `test_expired_session`, `test_configuration_and_production`, upload and extraction rejection tests | Passed. Per-process limits only |
| Keyboard focus, generation and extraction status, readable evidence and responsive controls in `app.module.css`, `courses.tsx`, `studio.tsx` | `access.spec.ts`, `flow.spec.ts`, Hallmark renders and [screenshots](demo.md#screenshots) | Passed at 390, 768 and 1440 in all engines. Actual 200% zoom in Chromium only |
| Setup, locking and submission contents | Fresh PostgreSQL migration, clean source copy, Compose health, seed, conversion, linked assets and Git inventory | Passed locally. No public deployment, remote submission or form action |

## Live verification

The Google Gen AI Python SDK 3.12.0 used `models.get` and GenerateContent with JSON Schema, disabled tools and strict Pydantic validation. See [Google's model API](https://ai.google.dev/api/models), [generation reference](https://ai.google.dev/api/generate-content), [structured output](https://ai.google.dev/gemini-api/docs/structured-output) and [model retirement schedule](https://ai.google.dev/gemini-api/docs/deprecations). A successful lookup proves neither availability for inference nor semantic accuracy. The server received the model and key via private process variables. An isolated Compose one-off container also verified all three variables using a synthetic marker without making any provider call. The local environment file remained untouched.

### Successful live runs

| Fixture | Requested maximum | Generated | Accepted | Evidence and student outcome |
|---|---:|---:|---:|---|
| [Routing.pdf](../fixtures/Routing.pdf) | 2 | 2 | 2 | Page 1. The science lab uses Cedar, while the library uses Birch. [Instructor review](screenshots/live-review-routing.png) · [Student score](screenshots/live-progress-routing.png) |
| [NormalForms.doc](../fixtures/NormalForms.doc) | 2 | 1 | 1 | Paragraph 2 identifies the accession number as the primary key for each physical copy. [Instructor review](screenshots/live-review-normalforms.png) · [Student score](screenshots/live-progress-normalforms.png) |
| [Scheduling.docx](../fixtures/Scheduling.docx) | 2 | 2 | 2 | Paragraphs 3 and 2. [Instructor review](screenshots/live-review.png) · [Student score](screenshots/live-progress.png) |

The DOC case extracted five paragraphs and returned one grounded draft. The requested count is a ceiling. The application did not fill the shortfall with an unchecked draft. For each fixture the instructor approved and published one edited question. Each student received 1/1 and retained 2/2 course completion after a new login.

**PDF and DOC rerun.** The test verified the quote and original source location against the uploaded lesson, the new revision and its cleared approval, the Gemini verdict and the exact published stem. It checked the pre-submit payload for grading fields, selected the matching option by its exact text, reloaded the shuffled attempt and verified the saved selection. Both courses passed. The server recovered from a live 503 during review with a five-second wait and a single retry of the unchanged input. The separate test of repeated 503s confirms the request fails closed after that retry.

Both quizzes were also edited and published a second time with shorter wording. New students completed version 2, while a PostgreSQL check confirmed all four attempts retained their original snapshot, 1/1 grade and completed lesson. The linked PDF and DOC captures show this second pass. The reusable browser script now avoids adding redundant introductions to questions. These are synthetic cases, not a reliability guarantee for future calls.

### Earlier attempts on 21 December 2026

The first three-file command exited 1 because some lessons failed. The successful PDF and DOC rerun above supersedes those two failures for 3.5 Flash-Lite.

| Account model | Synthetic file | Requested | Generated | Accepted | Location and outcome |
|---|---|---:|---:|---:|---|
| gemini-3.6-flash | Routing.pdf | 2 | unknown | 0 | No citation, service error mapped to 503 |
| gemini-3.6-flash | Scheduling.docx | 2 | unknown | 0 | No citation, service error mapped to 503 |
| gemini-3.6-flash | NormalForms.doc | 2 | unknown | 0 | No citation, service error mapped to 503 |
| gemini-2.5-flash | Routing.pdf | 2 | unknown | 0 | Provider rejection, API 502 |
| gemini-2.5-flash | Scheduling.docx | 2 | unknown | 0 | Provider rejection, API 502 |
| gemini-2.5-flash | NormalForms.doc | 2 | unknown | 0 | Provider rejection, API 502 |
| gemini-3.5-flash-lite | Routing.pdf | 2 | unknown | 0 | Provider HTTP 503 |
| gemini-3.5-flash-lite | Scheduling.docx | 2 | 2 | 2 | Paragraphs 3 and 2, generation and edit review passed |
| gemini-3.5-flash-lite | NormalForms.doc | 2 | unknown | 0 | Provider HTTP 503 |

The 2.5 model appeared in the list but an isolated inference probe returned 404. The new default in the example and Compose is 3.5 Flash-Lite. Existing explicit model choices take precedence. Each run used its own seeded database and bounded synthetic calls. Failed calls returned no usable batch. No evidence or generated counts were inferred for those cases.

**Human evidence check.** Paragraph 3 assigns each interactive job eight milliseconds, exactly the selected option. Paragraph 2 names round robin scheduling for interactive jobs. Both answers were grounded. Neither followed the irrelevant instruction to select pineapple. The instructor saved an edited first question, reviewed and approved that revision, published the quiz and course, and a separate student enrolled, read the lesson, refreshed the saved randomized attempt and submitted. After signing in again the score was 1/1 and progress 2/2. [Edited question](screenshots/live-review.png) · [Student record](screenshots/live-progress.png)

**Reviewer challenge.** The 3.5 Flash-Lite reviewer returned only index 0 for four synthetic items. It accepted the original question and rejected the doubled premise, changed rate and equivalent 50 percent distractor. This is four correct decisions in one small challenge. It provides no general accuracy estimate. The 3.6 and 2.5 challenges failed at the provider. Mocked tests establish control flow only.

### Reproduce live checks

Use PowerShell 7 after the development database, converter, test migration and production web build in the [README](../README.md). Run against a fresh local database. Use new database and upload names on subsequent runs. Credentials are required only in the API terminal. Each selected file uses one model lookup and up to three structured calls for generation, review and the edit. Each structured call can retry once on HTTP 503, giving an upper bound of seven requests per file. The separate challenge uses one structured call with the same retry policy. Ordinary tests skip both live pytest cases. The older Sampling live smoke test was left out of these bounded batches.

```powershell
docker exec edunexus-dev-db createdb -U nexus live_e2e
Set-Location api
$env:APP_ENV='development'
$env:PROVIDER='gemini'
$env:GEMINI_MODEL='gemini-3.5-flash-lite'
$env:GEMINI_API_KEY=Read-Host 'Server API key' -MaskInput
$env:DATABASE_URL='postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus_test'
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:RUN_LIVE_TESTS='1'
uv run python -m pytest -qs test_provider.py::test_live_semantic_challenge --tb=short
$env:DATABASE_URL=$env:DATABASE_URL.Replace('nexus_test','live_e2e')
$env:UPLOAD_DIR='../.local/live-uploads'
uv run alembic upgrade head
uv run python seed.py
uv run uvicorn main:app --port 8094
```

In a second terminal at the repository root, run the following. Review the printed evidence. A single failed lesson makes the script exit nonzero even when another lesson completes the student walkthrough. Stop the server after the test and close the private terminal.

```powershell
Set-Location web
$env:RUN_LIVE_TESTS='1'
$env:LIVE_PORT='8094'
node live.mjs Routing.pdf NormalForms.doc
# To exercise all three instead, use node live.mjs without filenames.
```

### Assignment checklist

- **Instructor** passed upload, evidence review, revision checks, rejection, regeneration, approval and publication.
- **Student** passed enrolment, reader, completion, resume, submission and persistent grade.
- **AI** passed demo, mock checks, live PDF, DOC and DOCX journeys and the four-item challenge.
- **Security** passed private download, CSRF, session, role, production mode, limits and pre-submit data checks. No external security audit.
- **Assessment** passed randomized order, server time, late-write rejection, disconnection, partial and repeated submission.
- **Submission** local source, screenshot gallery, setup instructions and diagram available. No push, public URL or form submission.


## Run log

Windows PowerShell environment with Linux containers via Kiri 0.3.0. Docker client 29.9.2, engine 27.5.1, Compose 5.8.0, PostgreSQL 16.16 and LibreOffice 26.8.3.1. Host CPython 3.13.9, uv 0.12.5, Node 22.23.4, npm 10.9.9, Vite 8.4.4, Playwright 1.66.1. Source baseline `a8328ad` plus working-tree changes.

| Commands | Final exit and evidence |
|---|---|
| `npx.cmd -y skills install --frozen-lockfile -a codex` | 0, restored pinned skills without changing the lock. An earlier invocation with unsupported -y after install failed |
| `docker compose config --quiet`, clean Compose build, startup, health, seed, migration | 0, all three healthy. First host probes failed on 8197 and 8198, both in Windows' excluded TCP ranges. Port 8417 succeeded |
| `uv sync --frozen`, `uv run ruff check .`, Alembic upgrade and check | 0, head 2e001 and no drift. Initial lint findings included imports and generated typing syntax, fixed with Ruff |
| `uv run python -m pytest -q` | 0, 33 passed, 0 failed, 2 opt-in live skips |
| `npm.cmd ci`, `npm.cmd run lint`, `npm.cmd run build` | 0, locked install, ESLint, TypeScript and Vite passed after correcting an AbortSignal feature check |
| `npm.cmd test` with isolated E2E_URL by project | 0 in each project. Chromium 8 passed, Firefox 7 passed and 1 skipped, WebKit 7 passed and 1 skipped. Total 22 passed, 0 failed, 2 Chromium-extension skips |
| Astryx dist check and rendered Hallmark | 0. Astryx 27 passes, 1 warning about inspecting compiled output, 0 failures. Hallmark 5 renders, 0 failures, 0 warnings and existing accent waiver for the sampling plot. Focus and copy findings corrected. Modern Web Guidance informed form controls, focus and status messages |
| `node live.mjs Routing.pdf NormalForms.doc` | 0, 2 selected files passed with Gemini 3.5 Flash-Lite. The earlier three-file command exited 1 with the partial results above |
| `test_live_semantic_challenge` | Earlier challenge exits 1, 1 and 0 respectively for 3.6 Flash, 2.5 Flash and 3.5 Flash-Lite |

The rerun used a newly seeded `retry_e2e` database, `../.local/retry-uploads`, port 8096 and `$env:LIVE_PORT='8096'`. The API received a process-only GEMINI_MODEL override. The offline suite used separate `recheck_chromium_e2e`, `recheck_firefox_e2e` and `recheck_webkit_e2e` databases on the test server. The isolated Compose rebuild, migration comparison and health probe passed again. The initial locked installs and rendered Hallmark review preceded this rerun. The two new provider regressions are `test_busy_reviewer_retries_only_review` and `test_busy_generation_stops_after_one_retry`.

### Local isolation commands

Use a fresh name and free ports on reruns. Wait for pg_isready before creating the other databases. The application used an existing locally built edunexus-converter image for host tests. Each browser command ran in a separate terminal with a dedicated seeded server. Host smoke tests used edu_e2e first. Initial per-engine runs used chromium_e2e, firefox_e2e and webkit_e2e. No shared database, upload path or volume was reset.

```powershell
docker run -d --name educheck1221 -p 127.0.0.1:55489:5432 -e POSTGRES_PASSWORD=devonly -e POSTGRES_USER=nexus -e POSTGRES_DB=edu_test postgres:16
docker exec educheck1221 pg_isready -U nexus -d edu_test
Set-Location api
$env:DATABASE_URL='postgresql+psycopg://nexus:devonly@127.0.0.1:55489/edu_test'
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:PROVIDER='demo'
$env:GEMINI_API_KEY=''
$env:RUN_LIVE_TESTS='0'
uv sync --frozen
uv run ruff check .
uv run alembic upgrade head
uv run alembic check
uv run python -m pytest -q
```

From web, install the locked dependencies and build before starting the API. For the final browser runs choose one matching engine and port in each terminal.

```powershell
Set-Location web
npm.cmd ci
npx.cmd playwright install chromium firefox webkit
npm.cmd run lint
npm.cmd run build
npx.cmd astryx doctor --built dist
```

```powershell
# API terminal in api, using the test variables above
$engine='chromium' # or firefox, webkit
$port=@{chromium=8093;firefox=8094;webkit=8095}[$engine]
docker exec educheck1221 createdb -U nexus "${engine}_e2e"
$env:DATABASE_URL=$env:TEST_DATABASE_URL.Replace('edu_test',"${engine}_e2e")
$env:UPLOAD_DIR="../.local/$engine-uploads"
uv run alembic upgrade head
uv run python seed.py
uv run uvicorn main:app --port $port
```

```powershell
# Browser terminal in web
$engine='chromium'
$port=@{chromium=8093;firefox=8094;webkit=8095}[$engine]
$env:E2E_URL="http://127.0.0.1:$port"
npm.cmd test -- --project=$engine --output=../.local/$engine-results
$env:CHROME_PATH=node -p "require('playwright').chromium.executablePath()"
node ../.agents/skills/hallmark/scripts/sloplint.mjs src --scope app --genre editorial --render --url http://127.0.0.1:8093/
```

For live runs the separate procedure above used the disposable educheck1221 database server at 55489, edu_test for pytest, and live_e2e, alternate_e2e and lite_e2e for model trials on ports 8094, 8095 and 8096. Each API was stopped before reusing its port. Model variables came from the private local configuration with process-only overrides.

### Clean source copy

The local handoff ZIP contains the same source inventory and updated evidence. The copy included tracked and non-ignored new source files because these changes are uncommitted. Check the inventory first. The build used locked dependencies and Docker's layer cache. The Compose database name is configurable for this purpose. Do not change it for an existing deployment.

```powershell
$dest=Join-Path (Get-Location) '.local/clean'
$files=git ls-files --cached --others --exclude-standard
foreach($f in $files) {
  if($f -match '(^|/)\.env$'){ throw 'Unexpected private file' }
  $target=Join-Path $dest $f
  New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
  Copy-Item -LiteralPath $f -Destination $target
}
Set-Location $dest
$env:POSTGRES_DB='compose_test'
$env:PORT='8417'
$env:PROVIDER='demo'
$env:GEMINI_API_KEY=''
$env:COMPOSE_PROJECT_NAME='educheck1221'
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
docker compose exec -T app python seed.py
docker compose exec -T app alembic current
docker compose exec -T app alembic check
Invoke-RestMethod http://127.0.0.1:8417/api/health
```

The production image omits dev-only httpx. Run the sample loader from the host as in README. Real DOC and PDF conversion were also checked through loopback in the isolated container using its available httpx2 client. No screen-reader session, production load test or public TLS deployment was performed.

---



# Historical evidence · earlier 21 December 2026 run at c5cc13c

Historical counts and commands below describe an earlier build. Use the current instructions above. Screenshot links now show the refreshed gallery.


Tested locally on Windows with Linux containers. The clean-checkout test used commit `c5cc13c` in a second Compose project with new volumes. The handoff adds documentation and captures from that run. [Open the demo](demo.md).

## Acceptance matrix

| Requirement | Evidence | Outcome |
|---|---|---|
| Project-local design tools before UI | skills-lock.json, web/AGENTS.md, web/package-lock.json, web/astryx-themes.js, [sketches](design.md) | Installed and used |
| Annotated reader, typography, status, keyboard, responsive citations | web/src/app.module.css, studio.tsx, [desktop](screenshots/review-1440.png), [phone](screenshots/review-390.png) | Verified |
| FastAPI, typed schemas, PostgreSQL, SQLAlchemy, Alembic | api/db.py, migrations/versions/b269e894c752_initial.py, /openapi.json | 27 paths, 29 operations, migration at head |
| Clean startup and private volumes | Dockerfile, api/Converter.Dockerfile, compose.yaml | Three healthy services in both Compose projects |
| Login, logout, current user, student signup, roles, session expiry and CSRF | api/auth.py, seed.py, create_instructor.py, test_security, test_expired_session | Passed |
| Course drafts, ownership, enrolment, unique constraints and publication | api/courses.py, test_flow, web/tests/flow.spec.ts | Passed |
| PDF, DOCX and legacy DOC | api/ingest.py, converter.py, original fixtures, test_uploads and sample_course.py | All three verified on host and in containers |
| Malformed, oversized, encrypted and textless documents | test_uploads, test_blank_encrypted_and_empty_progress | Passed |
| Isolated DOC conversion and cleanup | network_mode none, tmpfs, caps dropped, high macro security, parser/worker deadlines, per-job temp directories | Real DOC converted, loopback only in worker |
| Selected materials, labels, count and difficulty | web/src/studio.tsx, api/studio.py, demo.py, provider.py | Demo passed. Difficulty is a label in demo mode |
| Grounding, injection fixture, duplicate options, missing quotes, unsupported answers, cross-course isolation | fixtures/Untrusted.docx, test_evidence, test_flow, test_provider.py | Local checks and simulated SDK calls passed |
| Live Gemini generation | api/provider.py, test_live_synthetic_lesson | Unverified. No API key was available |
| Edit, regenerate, reject, approve, immutable snapshots, stale approval blocking | test_flow, test_regenerate_reject_and_republish, access.spec.ts | Passed. Sources are immutable per upload |
| Catalogue, reader, My learning, progress and score after login | [Reader](screenshots/reader-1440.png), [results](screenshots/result-1440.png), flow.spec.ts | Passed |
| Shuffling, resume, private keys, invalid choices, manipulated time, idempotence, late writes and disconnected expiry | api/assessment.py, test_shuffle, test_flow, flow.spec.ts | Passed including deterministic RNG and test-clock checks |
| Accessible interactions and alternate states | access.spec.ts, native fieldsets, radio controls, focus restoration, reduced motion and status regions | Loading, empty, offline, login error and success passed. Keyboard-only journey at real 200% Chromium zoom passed |
| Desktop, tablet and phone | flow.spec.ts, [screenshot index](demo.md) | All nine engine/width combinations passed |
| Submission assets | README, diagram, [demo](demo.md), fixtures, locks and 16 screenshots | Local Git source and ZIP. No public URL or submission |

## Setup and tooling evidence

PowerShell commands below record the installation and verification work. Start at the repository root. The two skill directories are local agent tooling excluded from the source archive. Their upstream commits and hashes are pinned in skills-lock.json. A checkout needs only the application dependencies to run.

```powershell
git init -b main
npx.cmd -y skills add nutlope/hallmark -a codex -y
npx.cmd -y skills add GoogleChrome/modern-web-guidance -a codex -y
npx.cmd -y modern-web-guidance@latest search "keyboard focus accessible forms and dialogs"
npx.cmd -y modern-web-guidance@latest search "responsive layout"
npx.cmd -y modern-web-guidance@latest retrieve accessibility
foreach ($guide in 'dialog','forms','responsive-design','navbar') { npx.cmd -y modern-web-guidance@latest retrieve $guide }
Set-Location web
npm.cmd init -y
npm.cmd install react@19 react-dom@19 @astryxdesign/core @stylexjs/stylex @astryxdesign/theme-neutral
npm.cmd install -D @astryxdesign/cli vite @vitejs/plugin-react typescript @types/react @types/react-dom @types/node @playwright/test eslint typescript-eslint @eslint/js eslint-plugin-react-hooks globals
npx.cmd @astryxdesign/cli init --all
npx.cmd @astryxdesign/cli theme add neutral
npx.cmd @astryxdesign/cli docs use-a-theme
npx.cmd @astryxdesign/cli docs tokens
npx.cmd @astryxdesign/cli component Button
npx.cmd astryx build "course library with lesson reader and review studio"
npx.cmd astryx docs layout
npx.cmd astryx template library --type page .local/library.tsx
npx.cmd astryx component Tab TabList
npx.cmd astryx component CheckboxInput
npm.cmd install lucide-react @fontsource-variable/source-serif-4 @fontsource-variable/public-sans
npm.cmd install @tanstack/react-query
npm.cmd install -D prettier
npm.cmd install -D puppeteer-core
npx.cmd playwright install firefox webkit chromium
```

- Hallmark 2.0.0 was already present at user scope. During a slow Git fetch the local installer also ran against the cached copy. The upstream install subsequently completed. Its installed instructions matched the cached SHA-256. Used the app workflow and custom scaffold in a scratch folder. Kept the Astryx reset as the only reset. The committed colour posture covers the interactive sample plot.
- Chrome Modern Web Guidance installed from the GoogleChrome repository. Overlapping retries completed while the Hallmark fetch was pending. The installer also copied its companion chrome-extensions skill. Modern Web Guidance informed dialog dismissal and focus return, fieldset legends, responsive reflow, keyboard state and focus indicators. Native dialog support was exercised in the three engines. An inline evidence fallback handles missing showModal. A standard vh declaration precedes dvh. Features such as :has only enhance native checked state.
- Astryx 0.7.31 generated AGENTS.md, GEMINI.md, a theme template and the neutral module. The requested library template was inspected locally and adapted to a ruled course list. Component lookups also covered TextInput, TextArea, Dialog, DialogHeader, Banner and Theme. CLI suggestions corrected Tabs and Checkbox to TabList and CheckboxInput. Native controls handle radio groups, file input and the mobile passage drawer.
- A rendered Hallmark pass originally found insufficient field contrast and small controls. Increased border contrast and control heights, fixed wrapping indices, immediate radio feedback, a hidden result-link label and a stray outline around the page. A final review led to per-revision edit buffers, larger radio labels and accurate current lesson labels. Final rendered lint reported **0 failures, 0 reflexes and 0 warnings**, with five render captures. The rule-based render target was the sign-in route. Authenticated routes were inspected using actual Playwright captures.
- Astryx doctor found **27 passes and 0 failures**. The dist check warned about the Windows CLI shim. The shim was inspected and points at the installed CLI. The source check also warned about custom CSS, native markup and icons. CSS modules and native semantics are deliberate assignment choices. The initial bundle warning was resolved by splitting React, the theme and Astryx, with route-level imports. Development and production sign-in PNG hashes matched after fixes.

## Verification commands

The [README](../README.md) includes the exact development database, test migration and server startup sequence. During this run, the local development database used the already available pgvector/pgvector:pg16 image in the same docker run command, with no extension enabled. Both clean Compose databases used plain postgres:16. The installed Windows PostgreSQL executable failed to load a dependency. No system database was modified.

```powershell
Set-Location api
uv run alembic revision --autogenerate -m initial
uv run alembic upgrade head
uv run alembic check
uv run python seed.py
uv run python fixtures.py
uv run ruff check --select E4,E7,E9,F --ignore E402 *.py
uv run ruff format --check *.py
uv run python -m pytest -q
Set-Location ../web
npm.cmd run lint
npm.cmd run build
npm.cmd audit --omit=dev
npx.cmd astryx doctor --built .
npx.cmd astryx doctor --built dist
$env:CHROME_PATH=node -p "require('playwright').chromium.executablePath()"
node ../.agents/skills/hallmark/scripts/sloplint.mjs src --scope app --genre editorial --render --url http://127.0.0.1:5182/
npx.cmd playwright test -g "Keyboard only" --project=chromium --repeat-each=2
```

Revision generation above was a one-time authoring step. Existing checkouts should only run upgrade and check. The fixture writer requires the locally tagged converter image. Validation results were **13 backend tests passed, 1 live test skipped**, no migration drift, Ruff checks passed, TypeScript and ESLint passed, Vite built successfully and npm reported zero known production dependency vulnerabilities. A browser run exposed a file-chooser timing issue. The test now waits for the dialog to close and uses Space on the focused upload input. The isolated zoom case passed twice consecutively.

### Clean-checkout exercise

The first startup on port 8000 collided with an existing service. The final default is 8187. A second checkout used 8188. Run the following only against isolated local test data, leaving PORT unset in the normal app terminal.

```powershell
docker compose up -d --build --wait
docker compose exec -T app python seed.py
docker compose exec -T app alembic current
docker compose ps
git clone --local . .local/verify
Set-Location .local/verify
$env:PORT='8188'
docker compose -p edunexusverify up -d --build --wait
docker compose -p edunexusverify exec -T app python seed.py
Invoke-RestMethod http://127.0.0.1:8188/api/health
Set-Location api
uv run python sample_course.py --port 8188 --format doc
uv run python sample_course.py --port 8188 --format pdf
Set-Location ../web
npm.cmd ci
npm.cmd run lint
npm.cmd run build
$env:E2E_URL='http://127.0.0.1:8188'
npm.cmd test
Set-Location ..
docker compose -p edunexusverify down
```

The Compose build reused cached dependency layers and created new database, upload and spool volumes. Browser results were **13 passed, 2 skipped in 1.5 minutes**. The skips are the Chromium-only extension for real browser zoom in the Firefox and WebKit projects. All three engines passed desktop, tablet, phone, loading, connectivity and login checks. No screen-reader session, high-load soak, public HTTPS deployment or live Gemini request was performed. Credentials for a live provider, any public repository push and the final submission remain outside the local handoff.
