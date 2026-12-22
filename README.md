# EduNexus AI

An instructor uploads a lesson, checks AI-generated questions against exact passages and publishes approved revisions. Students enrol, read the material, take a timed quiz and return to their saved score. Each attempt stays tied to the version on which it began.

[Demo script and screenshots](docs/demo.md) · [Verification record](docs/verification.md) · [Screen sketches](docs/design.md)

![Question editor with a highlighted supporting passage](docs/screenshots/review-1440.png)

## Run locally

Use Docker with Linux containers and Compose v2 or newer. The first build downloads Node, Python, PostgreSQL, LibreOffice and the locked dependencies. Run these commands from the repository root in PowerShell.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:PROVIDER='demo'
$env:GEMINI_API_KEY=''
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T app python seed.py
docker compose ps
Invoke-RestMethod http://127.0.0.1:8187/api/health
```

Copy the example only on first setup. The defaults also work without an environment file. Open [EduNexus](http://127.0.0.1:8187) or the [OpenAPI explorer](http://127.0.0.1:8187/docs). On a fresh database the course lists start empty. Use **Instructor** and [Sampling.docx](fixtures/Sampling.docx) to follow the walkthrough. To populate the original demo course automatically with [uv](https://docs.astral.sh/uv/) installed on the host, run `uv run --project api python api/sample_course.py` after seeding. It uses only loopback and the offline provider.

| Local account | Email | Demo password |
|---|---|---|
| Instructor | instructor@demo.test | LearnHere!24 |
| Student | student@demo.test | LearnHere!24 |

The shortcuts are available only in development demo mode. Use separate browser profiles for simultaneous sessions. Public registration creates student accounts. Demo credentials are intentionally public. Never use the demo database for a public deployment.

Compose applies `alembic upgrade head` before starting Uvicorn. Check the version with `docker compose exec -T app alembic current`. Use `docker compose logs --tail 80 app converter postgres` to diagnose startup. Stop with `docker compose down` to retain the named volumes. The app binds to loopback. Change PORT if the host port is busy. On Windows, check reserved ranges with `netsh interface ipv4 show excludedportrange protocol=tcp`. A port in a reserved range may fail on the host even with healthy containers.

## Architecture

```mermaid
flowchart LR
  I[Instructor] --> W[React 19 and Astryx]
  S[Student] --> W
  W -->|Same origin /api| A[FastAPI and Pydantic]
  A -->|SQLAlchemy| P[(PostgreSQL)]
  M[Alembic] --> P
  A --> F[(Private uploads)]
  A --> X[Bounded parser subprocess]
  X -->|DOC jobs on shared volume| L[Offline LibreOffice]
  X -->|Text and locations| A
  A --> G{Configured provider}
  G --> D[Local example bank]
  G -->|Selected text only| V[Gemini]
  A --> R[Revision review and immutable snapshots]
  R --> P
  T[Expiry sweep] --> P
```

- **Web** uses TypeScript, Vite and React Query. Astryx's generated neutral theme is extended with paper, ink, focus and action tokens. The single Astryx reset and base stylesheet load at entry. A CSS module handles custom composition. The reader, studio and attempt code load on demand. No analytics are sent.
- **Identity** uses Argon2id, opaque 12-hour sessions, a digest of each session token in PostgreSQL, HttpOnly SameSite=Lax cookies and Secure cookies in production. Browser mutations require `X-Requested-With: EduNexus`. Authenticated mutations also require `X-CSRF` from login or GET /api/me. No cross-origin API access is enabled.
- **Storage** uses a random private object key per immutable upload. Ownership or active enrolment is checked for every download and text read. PDF chunks retain page numbers. Word chunks retain body paragraph numbers. Each chunk has a material foreign key and a stable ID. Uploading again creates a separate lesson. There is no in-place source replacement that can silently change approved evidence.
- **Ingestion** checks signatures, limits files to 10 MiB and bounds parsing to 35 seconds, 200 PDF pages, 3,000 body paragraphs and 360,000 normalized characters. DOCX archives have member and expanded-size caps. The DOC worker has no network, runs without root or Linux capabilities and uses a read-only system, a temporary LibreOffice profile, macro security level 3, an 18-second conversion limit and a private spool. The worker rejects common macro-bearing streams before conversion through the parser. Scans require OCR elsewhere.
- **Publishing** is two-stage. Publishing a quiz copies approved current revisions, options and keys into a private immutable snapshot. Publishing a course makes its lessons and published quizzes visible. Adding a lesson to a published course makes it available immediately. Rejected questions stay outside subsequent publications. A course may contain lessons without a quiz.
- **Assessment** uses server-side randomness for each question and choice permutation, UTC timestamps, row locks, unique attempts and per-question upserts. The attempt DTO exposes only opaque IDs, stems, options, the student's saved selections, clock data and submission status. The browser uses a monotonic countdown. The server rejects late writes. A sweep runs every three seconds and catches overdue attempts after restart. Reads and submission also enforce expiry. Submission is idempotent. Unanswered items score zero.
- **Retakes and progress** allow one attempt per student per quiz, including after republication. Publish a new quiz for another attempt. Completion is completed lessons plus submitted quizzes divided by all lessons plus published quizzes. Each counts once regardless of grade. An empty course shows zero of zero and no percentage. Grades remain separate.

## Deleting and restoring courses and quizzes

Instructors can use the trash icon beside an item, **Delete course** on its management page, or **Delete quiz** in Review studio. Confirm **Move to Trash** to hide the item. Deletion is blocked during an active student attempt. In **My courses → Trash**, restore an item to its previous publication status. Restore the course first to see quizzes deleted separately. Saved questions, enrolments, progress and grades are retained.

Trash does not replace a backup of the private upload volume. If the deployment loses the original file, the server can supply a bundled sample with the same filename and matching extracted passages. Other missing originals require a storage backup.

## AI workflow

Set the following values in a private root `.env` for Compose. Host processes read environment variables directly. The instructor can check mode and configuration via GET /api/provider. The key stays on the server. This endpoint makes no network request and reports liveVerified as false even when a key is present. A real generation and review is the end-to-end check.

| Variable | Local default | Meaning |
|---|---|---|
| APP_ENV | development | production enables Secure cookies and disables seeding and demo mode |
| DEMO_LOGINS | unset | Set to 1 only for a shared non-production Gemini demo with seeded accounts |
| PROVIDER | demo | demo or gemini |
| GEMINI_API_KEY | empty | Server credential, required for live generation |
| GEMINI_MODEL | gemini-3.5-flash-lite | Model checked with the authenticated models.get call before generation |
| POSTGRES_PASSWORD | devonly | Use a random URL-safe value on the first production start |
| POSTGRES_DB | nexus | Database name for initial Compose setup. Keep unchanged on existing volumes |
| PORT | 8187 in Compose | Published host port in Compose. The standalone image listens on PORT or 8000 |
| DATABASE_URL | constructed by Compose | Required for containers and production. Accepts postgres://, postgresql:// and postgresql+psycopg:// |
| UPLOAD_DIR | /private in Docker | Private upload volume, defaults to uploads for a host process |
| DOC_JOBS | /jobs in Compose | Private shared spool. Without it the host parser starts an isolated Docker container |
| STATIC_DIR | ../web/dist | Built SPA directory relative to api |
| API_TARGET | http://127.0.0.1:8091 | Vite development proxy destination |
| TEST_DATABASE_URL | local nexus_test database | Must point to a dedicated database ending in _test |
| E2E_URL | http://127.0.0.1:8092 | Isolated browser test server |

**Demo mode** has six hand-authored examples. A question is offered only where its exact evidence appears in the selected text. Difficulty is a demonstration label in this mode. Arbitrary material can return no drafts. The sample course loader is exclusively for these fixtures. Rejected and replaced verified examples remain used in the quiz. For manual approval, the quote, answer, choices and explanation must match a fixture. The server accepts only its original stem and the editorial variants in api/demo.py. Try “How large is the Nyquist frequency as a fraction of the sampling rate?” Arbitrary edits can remain unapproved drafts.

**Live mode** uses a private server credential. In a fresh PowerShell 7 terminal at the root, after local seeding, use the following commands. Sign in manually using the development accounts. The app hides the demo shortcuts in Gemini mode. Verify the model against the account, since a model listing alone does not guarantee successful inference.

```powershell
$env:PROVIDER='gemini'
$env:GEMINI_MODEL='gemini-3.5-flash-lite'
$env:GEMINI_API_KEY=Read-Host 'Server API key' -MaskInput
docker compose config --quiet
docker compose up -d --build --force-recreate --wait app
docker compose exec -T app python -c "import auth,provider; print(auth.MODE,provider.configuration())"
Remove-Item Env:GEMINI_API_KEY
```

Use the original port and Compose project if customized. Keep credentials out of browser variables and source control. Never share unredacted Compose configuration. To return to offline mode use the demo commands above. Consult Google's [model lookup](https://ai.google.dev/api/models), [deprecations](https://ai.google.dev/gemini-api/docs/deprecations) and [structured output](https://ai.google.dev/gemini-api/docs/structured-output) references. No live error switches providers. See [live verification](docs/verification.md#live-verification) for the opt-in test. To run just the PDF and legacy Word cases, use `node live.mjs Routing.pdf NormalForms.doc` from web after starting the isolated live API.

The instructor picks 1 to 12 materials, difficulty and 1–10 drafts. The server sends up to 240 passages across all materials within a shared 48,000-character budget, their opaque IDs and up to 100 earlier stems from selected sources. It takes turns across documents, giving priority to the beginning, end and midpoint, then subdivides remaining ranges. Large passages may be clipped to preserve room for each region. The preview shows selected, skipped, sensitive and partial counts. Original chunk IDs and locations remain intact. Files, user profiles and application credentials are excluded. A heuristic skips obvious credential patterns. It cannot reliably identify private data. Submit only text you have permission to process externally.

Instructions and JSON evidence are separated. Tools and automatic function calls are disabled. Structural validation rejects malformed choices and unknown fields. Local checks require normalized unique stems, four distinct options, an exact quote, one verbatim answer in that quote and shared subject terms. A conservative local check also rejects new numerical values, common units and multipliers absent from the quote. A second model call checks the surviving questions for entailment and ambiguity. Saved live edits use that same semantic reviewer on the candidate and quote. Each SDK request has a 45-second timeout with SDK retries disabled. If a structured generation or review call returns HTTP 503, the server waits five seconds and retries only that call once. A failed reviewer never releases unchecked questions. The studio offers one explicit retry for transient generation errors. Errors distinguish missing configuration, quota, unavailable service, malformed output and insufficient evidence.

These checks can miss subtle errors, indirect prompt injection or misleading wording. They also reject some valid paraphrases. Instructors must compare the exact passage, key and explanation before approval. Edits and regeneration create a new unapproved revision. Publication rechecks revision identity and evidence. The same model reviewing its own output is not independent proof.

Migration `2e001` adds review status, feedback and a fingerprint covering revision ID, fields and source passage. Apply `uv run alembic upgrade head` from api or rebuild Compose after a backup. Legacy drafts and revisions checked under another mode require a fresh save, verification and approval. Published snapshots remain unchanged. Generation and edit review release the DB connection for Gemini, then lock the quiz and recheck ownership, current revision, evidence and duplicates. Replacements require both `replace` and `revision`. HTTP 409 asks the editor to refresh.

Each answer has a separate save queue. The latest choice stays in the current tab during a failure. Two delayed retries handle transient errors, followed by manual retry or a reconnect check. Only server saves survive a reload. The app warns before leaving with unsaved answers. No recovery data is written to browser storage. If a response goes missing after the server commits, that server save still counts. The server owns expiry and grading throughout.

Catalogue and My learning use scoped SQL aggregates. In-memory rolling limits per minute allow 60 logins per client address, 20 per email and 30 signups per address. Each instructor gets 12 live requests to generate or review edits, or 30 demo generations. HTTP 429 includes retry feedback. Limits reset on restart and apply per process. Configure trusted proxy forwarding and shared edge limits for a multi-worker deployment.

## Development and tests

Use Python 3.13 with uv, Node 22.23 or compatible, npm and Docker. The following procedure creates a separate host development database container. Run it once, then use `docker start edunexus-dev-db` when needed. Wait until pg_isready reports accepting connections before creating test databases.

```powershell
docker run -d --name edunexus-dev-db -p 127.0.0.1:55482:5432 -e POSTGRES_PASSWORD=devonly -e POSTGRES_USER=nexus -v edunexus-local:/var/lib/postgresql/data postgres:16
docker exec edunexus-dev-db pg_isready -U nexus
docker exec edunexus-dev-db createdb -U nexus nexus_test
docker exec edunexus-dev-db createdb -U nexus nexus_e2e
docker build -t edunexus-converter -f api/Converter.Dockerfile api
Set-Location api
uv sync --frozen
uv run alembic upgrade head
uv run python seed.py
uv run alembic check
uv run uvicorn main:app --port 8091
```

From a second terminal at the root run the frontend.

```powershell
Set-Location web
npm ci
npm run lint
npm run build
npm run dev -- --host 127.0.0.1 --port 5182
```

For backend tests, start a fresh terminal at the root. Live tests require both explicit RUN_LIVE_TESTS=1 and credentials. Ordinary runs keep them off. Tests write synthetic accounts to the dedicated test database.

```powershell
Set-Location api
$env:DATABASE_URL='postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus_test'
$env:TEST_DATABASE_URL=$env:DATABASE_URL
$env:RUN_LIVE_TESTS='0'
uv run ruff check .
uv run alembic upgrade head
uv run alembic check
uv run python -m pytest -q
```

For browser tests, use the production build and an isolated seeded database. The browser suite creates courses, enrolments and attempts. Start its API in the same test terminal, then run the web commands in another terminal.

```powershell
$env:DATABASE_URL='postgresql+psycopg://nexus:devonly@127.0.0.1:55482/nexus_e2e'
$env:UPLOAD_DIR='../.local/test-uploads'
$env:PROVIDER='demo'
$env:GEMINI_API_KEY=''
uv run alembic upgrade head
uv run python seed.py
uv run uvicorn main:app --port 8092
```

```powershell
Set-Location web
$env:E2E_URL='http://127.0.0.1:8092'
npx playwright install chromium firefox webkit
npm test
```

See [verification](docs/verification.md) for the clean Compose variant, design tooling, test scope and known limits.

## Deployment

### Standalone Docker service on Render

The root Dockerfile serves both the UI and the API. It runs Alembic before starting the HTTP server. Only Compose builds a connection string from `POSTGRES_PASSWORD`. The developer address `127.0.0.1:55482` points inside the web container when used on Render.

1. Select a dedicated [Render Postgres database](https://render.com/docs/databases) in the same account and region as the web service. In the web service's Environment settings, save the complete Internal Database URL as the secret `DATABASE_URL`. Keep it out of the frontend, repository and logs.
2. Set `APP_ENV=production`, `PROVIDER=gemini`, `GEMINI_MODEL` and the server secret `GEMINI_API_KEY`. Use the image's default start command. Redeploy and check that `/api/health` returns `{"ok":true,"demo":false}`. This checks startup and mode only. On a new database, run `python create_instructor.py` from the API directory in a trusted terminal connected to that database.
3. Provide persistent storage writable by UID 10001 at `/private` before accepting uploads you need to retain. Without persistent storage the original files disappear on redeploy. Extracted passages are stored in PostgreSQL. Without a shared converter spool the standalone container reads plain body text from Word 97–2003 DOC files in the resource-limited parser subprocess. Complex documents may require export to DOCX or PDF. Compose continues to use its separate network-disabled LibreOffice worker.

### Shared Gemini demonstration on Render

Use a separate demonstration database with synthetic lessons only. Set `APP_ENV=development`, `DEMO_LOGINS=1`, `PROVIDER=gemini`, a supported model and a server-only Gemini key. Seed both accounts with `python seed.py` after migrations if they are missing. Anyone can use these accounts and access their uploads. The service sets Secure cookies on Render. The health fields `demo` and `demoLogins` independently report offline generation and availability of the sign-in shortcuts.

The shared instructor has a PostgreSQL-backed limit of 50 outbound Gemini requests per UTC day, across restarts. A normal batch costs three requests for model lookup, generation and verification. Retries and edit reviews also count. An exhausted limit blocks further calls. To retire shared access on Render, disable `DEMO_LOGINS` with the Gemini provider active. Production rejects shared accounts, including existing sessions. Never attach a real student database to this demo.

### Docker Compose

1. Start with a fresh production database and volumes. Set APP_ENV=production, PROVIDER=gemini, the server key, a supported model and a unique URL-safe high-entropy POSTGRES_PASSWORD through a protected secret store. A changed environment variable will not rotate an existing PostgreSQL password.
2. Build the locked images, back up data and run `docker compose up -d --build --wait`. Startup applies Alembic migrations before serving requests. Run `docker compose exec app python create_instructor.py` in a trusted terminal. Never run the demo seed on a production database.
3. Terminate HTTPS with a reverse proxy such as Caddy. Point your domain to the host and use a Caddyfile site block with `reverse_proxy 127.0.0.1:8187`. Redirect HTTP, keep the database and spool private, set an 11 MiB request ceiling, allow at least 250 seconds for generation, and rate-limit authentication and generation. Only expose the HTTPS site. Verify Secure cookies through the public origin.
4. Retain and back up database and private uploads together. Restore-test them. Monitor health, failed conversions, generation quotas and overdue attempts. Keep the converter isolated. Review dependency licences, including PyMuPDF, before redistribution.

This is a single-host assignment build. Further hardening includes identity verification and recovery, edge throttling, malware scanning, deletion and retention policies, audited storage encryption, database pagination, and a separate durable generation queue. Only body paragraphs are extracted from Word. Tables, diagrams and scanned documents may need preprocessing. Representative sampling can miss individual facts. Retrieval or user-selected page ranges would improve long lessons.
