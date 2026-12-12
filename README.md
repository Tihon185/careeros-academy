# CareerOS Academy

Cloud-ready LMS for interactive Business Analysis and System Analysis training.

## Repository bootstrap

This repository is private. The source archive is imported through a one-time GitHub Actions workflow.

1. Open **Add file → Upload files**.
2. Upload the exact file `CareerOS_Academy_Cloud_Starter_v1.0.zip` to the repository root.
3. Commit it to `main`.
4. The workflow validates the archive, extracts the source tree, runs backend/frontend/SQL/Docker checks, removes the uploaded ZIP and commits the extracted project.

Do not upload real secrets, `.env` files, service-role keys, or production database dumps.

After the source import, follow:
- `README.md` — application overview and local development
- `SUPABASE_SETUP.md` — database and authentication setup
- `DEPLOY_RENDER.md` — cloud deployment
- `SMOKE_TESTS.md` — post-deployment checks

## Product principles

- Platform Core, Learning Engine, practice tool adapters and course packages are independent layers.
- Course content is versioned data, not hardcoded into UI/API.
- The MVP supports an owner and invited student; architecture is prepared for a future multi-tenant school.
- Payments and billing are out of scope.
