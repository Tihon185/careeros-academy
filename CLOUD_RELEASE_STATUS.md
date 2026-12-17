# CareerOS Academy — Cloud Release Status

Date: 2026-12-17  
Implementation track: cloud-first LMS foundation  
Status: **implementation package and course archives prepared; not yet deployed**

## Included in this release package

- React + TypeScript frontend and FastAPI backend in one Docker web service.
- Supabase Auth + PostgreSQL persistence, tenant-aware authorization checks and RLS migration.
- Owner bootstrap by allowlisted email and invitation-only Student onboarding.
- Owner Panel for invitations, student progress overview, Course Package import, preview and publication.
- Eight independent Course Packages / 40 lessons with protected true/false, single-choice, matching, ordering and multi-select assessments, plus practical assignments and specialist labs. Current package versions:
  - Requirements Engineering — 1.1.3
  - Agile Delivery — 1.1.3
  - SQL — 1.1.3
  - BPMN — 1.0.3
  - REST API — 1.0.3
  - System Analysis — 1.0.3
  - Portfolio — 1.0.3
  - Job Readiness — 1.0.3
- Learning Engine with text/theory, examples, accordion/tabs, single/multi-select, true/false, matching, ordering, practice submissions, notes, checkpoints, XP and final exam.
- BPMN 2.0 editor with structural validation and BPMN XML save/restore.
- SQL Playground with browser Web Worker and independent server-side PGlite execution on an isolated educational dataset.
- Supabase migration, Render blueprints, GitHub Actions CI and operational guides.
- Repaired recaps across all 40 lessons, with both learner-facing recap blocks and legacy lesson recap fields synchronised.

## Verification completed

- Backend pytest: **40 passed** in the verified CI run.
- Python `compileall`: passed.
- Node SQL runner syntax check and isolated PGlite smoke test: passed.
- Frontend TypeScript/Vite production build: passed in GitHub Actions.
- Docker image build: passed in GitHub Actions.
- Course packages: **8/8 validated**, five lessons each; protected answer payloads are separated from public course content.
- Course recap checks: **40/40 lessons**, three complete takeaways each, sentence punctuation, length limit and matching legacy recap arrays.
- Versioned ZIP rebuild: passed; all eight archives regenerated from canonical source and validated with the same `validate_course_package` function used by the production importer.
- Package archive consistency check: verifies committed ZIP contents match canonical source.

## Not completed / release gates

1. **Live Supabase project:** not yet created/migrated for the deployed application. Apply `supabase/migrations/0001_platform_core.sql`, configure Auth redirects and SMTP, create the allowlisted Owner account, and set server secrets in the hosting dashboard.
2. **Hosting:** no public service URL exists yet. The code bundle and package archives are prepared, but the platform is not a live website.
3. **Live authentication and RLS:** verify Owner bootstrap, Student invitation, two-identity tenant isolation, course enrollment and protected endpoints against the real Supabase project.
4. **Browser QA:** visual and interaction checks remain for desktop/mobile layouts, SQL Lab first run/retry, BPMN editor sizing/import/export, lesson completion, final assessment and persistence.
5. **Student email delivery:** invitation delivery to real learners requires a suitable custom SMTP provider.
6. **Recovery and production operations:** verify backup/restore and log redaction before using real student data.

## Deployment prerequisites

- A private GitHub repository owned by the Product Owner. Do not upload `.env` or any secret keys.
- A Supabase project and the migration above.
- Supabase Auth configured with email verification, invite redirect URL `${APP_URL}/auth/callback`, public sign-up disabled, and an SMTP provider suitable for invitation delivery.
- A hosting account connected to the private repository. Use `render.yaml` for the always-on Starter service; `render-free.yaml` is preview-only and has cold starts.
- Runtime variables set directly in the hosting environment: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `CAREEROS_OWNER_EMAIL`, `CAREEROS_ORG_NAME`, `APP_URL`, `ENVIRONMENT=production`.

Never send `SUPABASE_SECRET_KEY` in chat, add it to GitHub, or place it in a frontend/Vite variable.

## Scope boundaries

- No payments, checkout, subscriptions or billing.
- No public self-registration; students join through a personal Supabase invitation.
- MVP supports one primary workspace in the application UX; database and authorization model are tenant-aware for future school expansion.
- Full instructor grading queue, visual Course Builder/CMS, cohort analytics and multi-workspace switching are future phases.
- Open-ended work uses guided rubrics and model solutions; human mentor grading is not yet implemented.
- English speaking practice remains outside the LMS, in ChatGPT sessions.
