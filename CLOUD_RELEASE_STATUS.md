# CareerOS Academy — Cloud Release Status

Date: 2026-12-11  
Implementation track: cloud-first LMS foundation  
Status: **deployment package prepared; not yet deployed**

## Included in this release package

- React + TypeScript frontend and FastAPI backend in one Docker web service.
- Supabase Auth + PostgreSQL persistence, tenant-aware authorization checks and RLS migration.
- Owner bootstrap by allowlisted email and invitation-only Student onboarding.
- Owner Panel for invitations, student progress overview, Course Package import, preview and publication.
- Eight independent Course Packages / 40 lessons. Package versions: Requirements Engineering 1.1.0, Agile Delivery 1.1.0, SQL 1.1.0; BPMN, System Analysis, REST API, Portfolio and Job Readiness 1.0.0.
- Learning Engine with text/theory, examples, accordion/tabs, single/multi-select, true/false, matching, ordering, practice submissions, notes, checkpoints, XP and final exam.
- BPMN 2.0 editor with structural validation and BPMN XML save/restore.
- SQL Playground with browser Web Worker and independent server-side PGlite execution on an isolated educational dataset.
- Supabase migration, Render blueprints, GitHub Actions CI and operational guides.

## Verification completed in this environment

- Backend pytest: **40 passed**.
- Python `compileall`: passed.
- Node SQL runner syntax check: passed.
- Frontend TS/TSX syntax transpilation: 8 source files, 0 syntax/transpile diagnostics.
- Course packages: 8/8 pass package validation, 5 lessons each; protected answer payloads are separated from public course content.
- Additional checks: matching/ordering private graders, SQL dataset asset references, lesson progression, invitation acceptance/enrollment, tenant isolation, private drafts, practice submission rules, BPMN references, SQL concurrency limits, protected Supabase secret handling.

## Not completed / release gates

1. **Frontend type-check and production Vite build:** not verified here. DNS access to `registry.npmjs.org` fails with `EAI_AGAIN`, so npm dependencies could not be installed in this runtime. GitHub Actions is configured to perform the actual build after code is pushed to GitHub.
2. **Docker image build:** not verified in this runtime because Docker is unavailable. GitHub Actions includes a Docker build job; Render will build the same Dockerfile on deployment.
3. **Supabase production project:** not created or migrated. The user must create a project, apply `supabase/migrations/0001_platform_core.sql`, configure Auth redirects and SMTP, create the allowlisted Owner account, and set server secrets in Render.
4. **Hosting:** no Render service or public URL exists yet. The code bundle is ready for upload; it is not a live website.
5. **Dependency lockfile:** `package-lock.json` has not been generated because npm registry access is unavailable in this environment. Generate and commit it on a machine/CI runner with registry access before treating builds as fully reproducible.
6. **Production security and recovery:** RLS needs a live Supabase test with Owner and Student identities; verify backup/restore and SMTP invitation delivery before using real student data.

## Deployment prerequisites

- A new **private** GitHub repository owned by the Product Owner. Do not upload `.env` or any secret keys.
- A Supabase project and the migration above.
- Supabase Auth configured with email verification, invite redirect URL `${APP_URL}/auth/callback`, public sign-up disabled, and an SMTP provider suitable for invitation delivery.
- Render account connected to the private repository. Use `render.yaml` for the always-on Starter service; `render-free.yaml` is preview-only and has cold starts.
- Runtime variables set directly in Render: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `CAREEROS_OWNER_EMAIL`, `CAREEROS_ORG_NAME`, `APP_URL`, `ENVIRONMENT=production`.

Never send `SUPABASE_SECRET_KEY` in chat, add it to GitHub, or place it in a frontend/Vite variable.

## Scope boundaries

- No payments, checkout, subscriptions or billing.
- No public self-registration; students join through a personal Supabase invitation.
- MVP supports one primary workspace in the application UX; database and authorization model are tenant-aware for future school expansion.
- Full instructor grading queue, visual Course Builder/CMS, cohort analytics and multi-workspace switching are future phases.
- Open-ended work uses guided rubrics and model solutions; human mentor grading is not yet implemented.
- English speaking practice remains outside the LMS, in ChatGPT sessions.
