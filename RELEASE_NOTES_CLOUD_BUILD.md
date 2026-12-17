# CareerOS Academy — Cloud Build Release Notes

## Scope

This bundle is the cloud-oriented implementation aligned to the Discovery/SRS v0.3 baseline. It supersedes the earlier single-user SQLite prototype as the implementation track for the cloud application.

## Included

- React + TypeScript frontend served by a FastAPI Docker service.
- Supabase Auth and PostgreSQL persistence, multi-tenant organization schema, RLS policies and immutable published course versions.
- Owner bootstrap by allowlisted email; closed invitation-only student onboarding.
- Owner invitation panel, invitation acceptance, enrollment, student progress overview.
- Course package import, validation, preview and publication.
- Eight independent Course Packages, 40 lessons total, with immutable version increments:
  - Requirements Engineering, Agile Delivery and SQL: 1.1.3.
  - BPMN, REST API, System Analysis, Portfolio and Job Readiness: 1.0.3.
- Interactive learning coverage: 40 protected true/false micro-checks, 80 single-choice checkpoints, 8 matching drills, 8 ordering challenges, 8 multi-select drills, 40 practical submissions, five SQL labs and five BPMN labs.
- Learning blocks, checkpoints, practice submissions, notes, progress and XP ledger.
- BPMN 2.0 editor/validator and isolated SQL practice using PGlite.
- SQL runner concurrency limit and execution timeouts.
- Deterministic Course Package ZIP builder and production-validator check.
- Dockerfile, Render Blueprints, Supabase migration, CI workflow and deployment/smoke-test documentation.

## Verification

- Backend tests: 40 passed in GitHub Actions.
- Python compileall: passed.
- Node SQL runner syntax and isolated PGlite smoke test: passed.
- Vite TypeScript/production build: passed.
- Docker image build: passed.
- Course packages: 8 of 8 validated; 40 lessons total; protected assessment payloads not included in public lesson content.
- Recap repair: all 40 Russian-locale lessons have three complete takeaways; the duplicated legacy recap data is synchronised. All 120 strings meet the 180-character limit and sentence punctuation check.
- Versioned archive generation: eight ZIPs rebuilt from canonical sources and checked using the production Course Package validator.
- Archive consistency: `scripts/rebuild_course_packages.py --check` compares the committed archives with the source folders.

## Not yet verified / not deployed

- No Supabase project has been provisioned and migrated for the deployed application.
- No hosting service has been deployed; there is no public application URL.
- Live RLS, Owner/Student authentication, invitation delivery and cross-tenant isolation need staging verification.
- Browser-based visual QA and complete learner-flow smoke tests remain open.
- Invitation email delivery needs a configured custom SMTP provider.
- Production backup/restore and operational security must be verified before storing real student data.

## First deployment dependencies

1. A private GitHub repository owned by the Product Owner.
2. A Supabase project with the included SQL migration applied.
3. A hosting account connected to the private GitHub repository.
4. Runtime environment variables entered directly in hosting settings, never committed to source control.

Do not put the Supabase secret key in Vite variables, browser storage, GitHub, screenshots, or chat messages.
