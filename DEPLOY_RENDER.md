# Deploy CareerOS Academy to Render

CareerOS is deployed as one Docker Web Service: the React frontend is built during image creation and served by FastAPI. Supabase remains the managed identity/database layer.

## 1. Create a private GitHub repository

1. In GitHub, create a new **private** repository, e.g. `careeros-academy`.
2. Upload the complete contents of this project directory to its `main` branch (including hidden files such as `.github/`, `.dockerignore`, and `.env.example`).
3. Do not upload `.env`, local database files, credentials, or personal student data.
4. Wait for the GitHub Actions workflow to finish. It tests the backend and builds the frontend.

## 2. Prepare Supabase first

Complete `SUPABASE_SETUP.md`. You need the project URL, publishable key, secret key and Owner email before deployment.

## 3. Create the Render service

1. Open https://render.com and connect the GitHub account.
2. Select **New → Blueprint** and choose the private `careeros-academy` repository.
3. Render detects `render.yaml` and proposes an always-on Starter Docker service in Frankfurt.
4. Confirm the service creation.
5. Add the values requested for the `sync: false` variables:
   - `SUPABASE_URL`
   - `SUPABASE_PUBLISHABLE_KEY`
   - `SUPABASE_SECRET_KEY`
   - `CAREEROS_OWNER_EMAIL`
   - `APP_URL` (use the actual HTTPS URL Render assigns, e.g. `https://careeros-academy.onrender.com`)
6. Keep `ENVIRONMENT=production` and `CAREEROS_ORG_NAME=CareerOS Academy`.
7. Trigger/retry deploy if environment values were entered after the initial build.

The `render.yaml` uses a paid always-on Starter plan to avoid free-plan spin-downs. Review the current Render pricing and service limits before confirming the service.

## 4. Free preview option

For a no-cost personal preview, use **New → Blueprint** with `render-free.yaml` instead. It uses Render's Free plan. Expect cold starts after inactivity and the plan's documented service/resource limits. This is not a suitable always-on production configuration. All learning state remains in Supabase, not in the container filesystem.

## 5. Set the Supabase Auth redirect URL

After Render assigns the exact URL:

- Site URL: `https://YOUR-SERVICE.onrender.com`
- Redirect URL: `https://YOUR-SERVICE.onrender.com/auth/callback`

Also confirm custom SMTP is enabled before inviting a Student email outside the Supabase team.

## 6. Verify deployment

Open:

- `https://YOUR-SERVICE.onrender.com/api/health`
- `https://YOUR-SERVICE.onrender.com/api/health/ready`

Then use `SMOKE_TESTS.md` to test Owner and Student workflows. Do not invite a real student until migration, invitation flow, RLS, and backups have been checked.

## 7. Automatic deployment

The Render Blueprint has `autoDeploy: true`. Commits pushed to `main` trigger a new deploy. Published course versions are immutable; updates should be uploaded as a new Course Package version.

## 8. Production-readiness note

Before using CareerOS as a paid school, revisit hosting/database plan limits, daily backup and restore, monitoring/alerts, SMTP reliability, privacy notice/GDPR roles and retention, terms of service, and an independent security review. Payments remain out of scope until a separate requirement is approved.

## SQL sandbox resource limits

The API limits concurrent isolated PGlite processes to two per application instance. Further requests wait up to six seconds and then receive HTTP 429 with a retry message. Each SQL process has its own execution timeout; cancelled/timed-out requests terminate their child process. This protects a small instance from a burst of expensive educational queries. Review these limits with load tests before increasing the student cohort.
