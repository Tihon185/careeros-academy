# CareerOS Academy — cloud-ready LMS foundation

CareerOS Academy is a modular learning platform for Business Analysis and System Analysis. The platform is designed cloud-first: React/Vite frontend + FastAPI backend in one Docker web service, Supabase Auth + PostgreSQL for identity and persistent data, and versioned course packages kept separate from platform code. The database is Supabase PostgreSQL, not a local SQLite file; the schema migration and Russian first-run guide are included in this repository.

## Product decisions

- Personal academy first, school-ready multi-tenant data model.
- Private access only. Public sign-up is disabled; the Owner invites Students.
- No payments, checkout, subscriptions, or billing in this release.
- Platform Core, Learning Engine, Practice Tool Adapters, and Course Packages are separate layers.
- Course packages are versioned, validated, previewed, and published. Published versions are immutable.
- The first seed library contains eight course packages and forty lessons.
- English speaking practice remains outside the LMS, in the user's ChatGPT sessions.

## Architecture

```text
Browser (React + TypeScript + Vite)
  ├─ Supabase Auth (publishable key only)
  ├─ Course Player / Assessment Engine
  ├─ BPMN 2.0 Modeler (bpmn-js, attribution retained)
  └─ SQL Lab (PGlite in an isolated browser database)
          │ HTTPS / Bearer session token
          ▼
FastAPI (Docker web service)
  ├─ Authorization / tenant and enrollment checks
  ├─ Learning workflow and server-side scoring
  ├─ Course Package import / validation / publishing
  ├─ Isolated SQL grader (ephemeral PGlite via Node)
  └─ Admin / invitation / progress APIs
          │ server-only Supabase secret key
          ▼
Supabase Auth + PostgreSQL + RLS
```

Course text and lesson definitions live in `course-packages/`; ZIPs in `packages/` are deterministic build outputs regenerated from those canonical folders during Windows bundle creation and Docker image builds. The frontend and API render supported block types; they do not hardcode the wording of a particular course. Adding a course that uses existing block types does not require an application deployment. A new interactive block type requires a new renderer/adapter and validator.

## Repository structure

- `frontend/` — React application, Course Player, BPMN and SQL practice tools.
- `backend/app/` — FastAPI application, Supabase gateway, Course Package engine, isolated SQL runner.
- `backend/tests/` — unit and API behaviour tests.
- `supabase/migrations/` — database schema, RLS policies and immutable content protections.
- `packages/` — seed course ZIP files.
- `course-packages/` — canonical, expanded source content packages.
- `scripts/rebuild_course_packages.py` — deterministic ZIP builder and production-validator check for all course packages.
- `scripts/build_windows_bundle.py` — rebuilds the eight course archives and creates a clean Windows source ZIP with the database migration; excludes local secrets and development caches.
- `docs/` — ADRs and Course Package schema/specification.
- `Dockerfile` — cloud build and runtime image.
- `render.yaml` — always-on Starter service blueprint.
- `render-free.yaml` — free preview blueprint (cold starts; not production).

## Database and first-run setup

Read [DATABASE_SETUP_RU.md](DATABASE_SETUP_RU.md) before the first sign-in. It explains how to create the Supabase PostgreSQL schema, configure Auth, and allow the Owner bootstrap to import all eight course packages. The old `careeros.db` from the 0.2.0 prototype is not used by this cloud-first version.

## Local development on Windows (without Docker)

The easiest option is the bundled launcher:

1. Install **Node.js 22 LTS** and **Python 3.12 or 3.13**. The launcher prefers 3.12 and automatically falls back to 3.13.
2. Double-click `run.bat` in the repository root.
3. On the first run, it creates `.env` and opens it in Notepad. Fill in the four required Supabase/Owner values, save and close Notepad.
4. Double-click `run.bat` again. It installs dependencies, opens separate backend/frontend console windows and launches `http://localhost:5173`.

The launcher never overwrites an existing `.env`. It also refuses to start while example placeholders remain. Close the two service console windows to stop the application.

### Supabase setup required before the first full sign-in

- Apply `supabase/migrations/0001_platform_core.sql` in the Supabase SQL Editor.
- Set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY` and `CAREEROS_OWNER_EMAIL` in the root `.env`.
- Set `APP_URL=http://localhost:5173` and keep `ENVIRONMENT=development`.
- Add `http://localhost:5173/auth/callback` to Supabase Authentication → URL Configuration → Redirect URLs.
- Create/confirm the Supabase Auth user whose email exactly matches `CAREEROS_OWNER_EMAIL`.

The secret key belongs only in this root `.env` file. Do not put it in a `VITE_...` variable, frontend file, GitHub or chat. Python loads the root `.env` automatically; values already set in the terminal take precedence.

### Manual start (alternative)

Backend terminal:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 10000
```

Frontend terminal:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173`. Vite forwards `/api/*` requests to FastAPI on port 10000. The manual command above uses Python 3.13; use `py -3.12` instead when running with Python 3.12.

## Cloud deployment

See `CLOUD_RELEASE_STATUS.md` for the exact build/deployment status and open release gates. This source package is not yet a live website.

Follow these documents in order:

1. `SUPABASE_SETUP.md` — create the project, apply the migration, configure Auth, SMTP and redirect URLs.
2. `DEPLOY_RENDER.md` — push to a private GitHub repository, create a Render Blueprint, set secrets and deploy.
3. `SMOKE_TESTS.md` — verify Owner, Student, lesson progression, SQL/BPMN labs and persistence.

Do not put the Supabase secret key in Vite environment variables, the browser, GitHub, screenshots, or chat messages. Only `SUPABASE_PUBLISHABLE_KEY` is returned by `/api/config`; `SUPABASE_SECRET_KEY` is used exclusively by FastAPI.

## Environment variables

See `.env.example`. Production requires:

- `SUPABASE_URL`
- `SUPABASE_PUBLISHABLE_KEY`
- `SUPABASE_SECRET_KEY` (server-only)
- `CAREEROS_OWNER_EMAIL` (the first Owner email; must match the Auth user)
- `CAREEROS_ORG_NAME`
- `APP_URL` (the deployed HTTPS origin)
- `ENVIRONMENT=production`

## Tests

```bash
PYTHONPATH=backend pytest -q backend/tests
python -m compileall -q backend/app
node --check backend/app/sql_runner.mjs
npm install
npm run build
```

GitHub Actions repeats backend tests and frontend build on pushes and pull requests to `main`.

## Important release limitations

- This is a cloud-ready implementation package, not a deployed service. A real Supabase project and hosting account must be configured by the account owner.
- The production frontend build and Docker image are verified by GitHub Actions. The Windows release bundle and Docker image regenerate the eight versioned ZIPs from canonical source folders and validate them with the same production importer before packaging.
- Instructor grading and full visual Course CMS are future phases; open-ended MVP work uses rubric-guided self-review and model solutions after submission.
- AI grading is not used to award mastery or XP.
- SQL Lab runs only on an isolated educational dataset. It never connects to the production Supabase database.
- The bpmn.io attribution/watermark must remain visible in the BPMN editor.
- Render Free services spin down after inactivity and are suitable for preview only. Use paid always-on hosting for a dependable school experience.
- Supabase Free projects may pause after prolonged inactivity and do not include automatic backups; review the plan requirements before using real student data.

## Current cloud-build verification status

The source bundle has been checked with:

- Backend pytest suite: 40 passed.
- Python bytecode compilation: passed.
- SQL runner JavaScript syntax check: passed.
- Frontend TS/TSX syntax transpilation: 8 source files, 0 syntax/transpile errors.
- All eight Course Packages: validated; five lessons each; protected answer payloads are separated from public lesson content. All 40 recap blocks use the package locale (`ru-RU`), contain three complete takeaways and match the legacy `lesson.recap` field. Current versions: Requirements Engineering, Agile Delivery and SQL `1.1.4`; BPMN, API, System Design, Portfolio and Job Readiness `1.0.4`. Every lesson now includes an additional practitioner field guide with concrete decisions, edge cases and verification steps. All 40 lessons include spaced checkpoints; structured drills add matching, ordering and multi-select practice across the course catalogue.
- All 40 recap blocks now contain three complete, concise takeaways; the duplicated legacy `lesson.recap` arrays are synchronised.
- SQL sandbox concurrency: at most two isolated PostgreSQL runner processes per API process; excess requests receive HTTP 429 after the queue timeout.

The production Vite build, Docker image build and Chromium learner journey passed in GitHub Actions run [50049970162](https://github.com/Tihon185/careeros-academy/actions/runs/50049970162) on commit `4e1d6acf032bf719668d1a9a0c5045f592c71441`. The branch received a documentation-only commit after that run; the local-development launch adjustments are being validated by CI separately. A `package-lock.json` is not committed yet, so local `npm install` resolves dependencies from `package.json`. This does not mean the service is deployed: live Supabase configuration and hosting smoke tests remain release gates.

## Product requirements baseline

The approved-for-review Discovery baseline is included at `docs/product/CareerOS_Academy_SRS_v0.3.docx`. It remains a Draft for Product Owner sign-off. The current implementation is a cloud build aligned to that baseline, not a fully launched production school.

For publishing the source to a private GitHub repository, follow `GITHUB_PUBLISH_GUIDE.md`.
