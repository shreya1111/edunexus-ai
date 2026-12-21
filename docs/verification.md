# Requirement-to-evidence record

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
