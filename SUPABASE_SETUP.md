# Supabase setup — CareerOS Academy

This setup is performed once by the project owner. Do not send secret keys in chat or commit them to Git.

## 1. Create a Supabase project

1. Open https://supabase.com/dashboard and create a new project.
2. Choose a strong database password and store it in a password manager.
3. Select a region close to the application users (Frankfurt is a reasonable starting point for Europe).
4. Wait for the project to finish provisioning.

## 2. Apply the database migration

1. Open **SQL Editor** in the Supabase project.
2. Open `supabase/migrations/0001_platform_core.sql` from this repository.
3. Paste the complete file into a new SQL query and run it.
4. Confirm that the migration completes without errors.
5. The migration creates the multi-tenant schema, course tables, progress records, invitations, audit events, RLS policies, and published-content immutability triggers.

Do not manually create a second copy of these tables. Future migrations will be numbered `0002_...sql`, `0003_...sql`, etc.

## 3. Configure Auth

1. Go to **Authentication → Providers → Email**.
2. Keep email/password sign-in enabled.
3. Disable **Allow new users to sign up**. Students must enter via an Owner invitation.
4. Enable email confirmation.
5. In **URL Configuration**, set the Site URL to the deployed app origin, for example `https://YOUR-SERVICE.onrender.com`.
6. Add the exact redirect URL `https://YOUR-SERVICE.onrender.com/auth/callback` to the allowed Redirect URLs.
7. For local development with the Vite server, add `http://localhost:5173/auth/callback` to the allowed Redirect URLs and set `APP_URL=http://localhost:5173` in the root `.env`. If testing a locally built frontend served directly by FastAPI instead, use the actual local origin (the default combined-server port is 10000). Remove local redirect URLs from production settings when no longer needed.

## 4. Configure email delivery

Supabase's built-in SMTP is for testing and restricts delivery to pre-authorized team addresses. To invite a real student, configure a custom SMTP provider in **Authentication → SMTP Settings** and verify sender/domain settings. Supabase Auth sends the invitation email; the CareerOS server does not store or send the raw invite token.

## 5. Create the first Owner account

1. Open **Authentication → Users**.
2. Create the first user manually with the email that will be set as `CAREEROS_OWNER_EMAIL`.
3. Confirm the email / mark it as verified in the dashboard.
4. Set an initial password securely and sign in once through the deployed app.
5. On the first successful `/api/bootstrap`, CareerOS creates the Owner workspace and seeds the eight bundled Course Packages.

Do not use the public sign-up page; public registration is intentionally disabled.

## 6. Copy API keys to hosting environment

Open **Project Settings → API** (or the current API Keys page in Supabase):

- Project URL → `SUPABASE_URL`
- Publishable key (`sb_publishable_...`) → `SUPABASE_PUBLISHABLE_KEY`
- Secret key (`sb_secret_...`) → `SUPABASE_SECRET_KEY`

The secret key is server-only. Put it in Render environment variables. Never add it to `.env.example`, frontend variables, a `VITE_` variable, source control, or browser storage.

## 7. Verify

After Render deployment:

- Open `/api/health` and confirm `supabase_configured` is true.
- Open `/api/health/ready` and confirm `status=ready` and `database=connected`.
- Sign in as Owner and confirm the workspace and seed courses appear.
- Send one Student invitation and test the complete email confirmation / password setup flow.
- Confirm Student sees only enrolled published courses and their own notes/progress.

## Free-plan considerations

Supabase Free currently includes a limited database quota and can pause projects after a week of low activity. It also does not include automatic daily backups. For production student data, choose a plan with automatic backups and an uptime policy appropriate to the school. Export data regularly during the pilot.
