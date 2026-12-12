# CareerOS Academy — Cloud Build Release Notes

## Scope

This bundle is the first cloud-oriented implementation aligned to the Discovery/SRS v0.3 baseline. It supersedes the earlier single-user SQLite prototype as the implementation track for the cloud application.

## Included

- React + TypeScript frontend served by a FastAPI Docker service.
- Supabase Auth and PostgreSQL persistence, multi-tenant organization schema, RLS policies and immutable published course versions.
- Owner bootstrap by allowlisted email; closed invitation-only student onboarding.
- Owner invitation panel, invitation acceptance, enrollment, student progress overview.
- Course package import, validation, preview and publication.
- Eight independent Course Packages, 40 lessons total.
- Learning blocks, checkpoints, practice submissions, notes, progress and XP ledger.
- BPMN 2.0 editor/validator and isolated SQL practice using PGlite.
- SQL runner concurrency limit and execution timeouts.
- Dockerfile, Render Blueprints, Supabase migration, CI workflow and deployment/smoke-test documentation.

## Verification

- Backend tests: 40 passed.
- Python compileall: passed.
- Node SQL runner syntax: passed.
- TS/TSX syntax transpilation: 8 files, zero syntax errors.
- Course packages: 8 of 8 validated; 40 lessons total; protected assessment payloads not included in public lesson content.
- Matching and ordering checkpoint types are supported by the Course Player and protected server-side graders.
- SQL Lab dataset references are cross-validated against package assets; BPMN validation checks flow references and event constraints.
- SQL sandbox limits concurrent processes, queue time and execution duration.

## Not yet verified / not deployed

- The Vite production build and Docker image were not built in the current environment because DNS access to `registry.npmjs.org` failed with `EAI_AGAIN`.
- No Supabase project has been provisioned or migrated.
- No Render service has been deployed.
- Invitation email delivery needs a configured custom SMTP provider.
- Production RLS, backup/restore and security review must be verified before storing real student data.

## First deployment dependencies

1. A new private GitHub repository owned by the Product Owner.
2. A Supabase project with the included SQL migration applied.
3. A Render account connected to the private GitHub repository.
4. Runtime environment variables entered directly in Render, never committed to source control.

Do not put the Supabase secret key in Vite variables, browser storage, GitHub, screenshots, or chat messages.
