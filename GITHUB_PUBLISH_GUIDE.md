# Publish CareerOS Academy source to a private GitHub repository

This guide is for the project owner. The application source and course packages should remain in a **private** repository while the LMS is in pilot.

## Option A — GitHub Desktop (recommended on Windows)

1. Download and install GitHub Desktop from https://desktop.github.com/.
2. Create a new **private** repository in your GitHub account named `careeros-academy`.
3. Choose the extracted CareerOS cloud project folder as the local repository path, or clone the empty private repository and copy the project files into that folder.
4. Confirm hidden project files are included: `.github/`, `.dockerignore`, `.gitignore`, `.env.example`, `Dockerfile`, and the Render YAML files.
5. Do **not** copy a real `.env` file, passwords, Supabase secret keys, database dumps with personal data, or test users into the repository.
6. Commit the files with a message such as `Initial cloud-ready CareerOS Academy implementation` and click **Publish repository**. Confirm that repository visibility is **Private**.
7. Open the repository on GitHub and confirm the Actions tab shows the `CareerOS Academy CI` workflow.

## Option B — existing private repository

Upload the project contents to the repository's `main` branch. Preserve the directory structure exactly. Do not upload the ZIP as the only repository file: Render needs the actual `Dockerfile`, `render.yaml`, frontend, backend, migrations and course packages in the repository tree.

## Next: Render

1. Create a Render account and connect the GitHub account.
2. Choose **New → Blueprint** and select `careeros-academy`.
3. Render reads `render.yaml` for the always-on Starter service. For a temporary no-cost preview, use `render-free.yaml` instead and expect cold starts.
4. Enter the Supabase variables in Render's environment UI. Never commit or paste the server secret key into source control.
5. Wait for the GitHub Actions frontend build and Render Docker build to finish before proceeding to UAT.

## Deployment blockers to clear

- Create a Supabase project and apply `supabase/migrations/0001_platform_core.sql`.
- Disable public sign-up in Supabase Auth and create the Owner account manually.
- Configure a custom SMTP sender before inviting an external student.
- Add the final Render URL to Supabase Auth Site URL and Redirect URLs.
- Complete `SMOKE_TESTS.md` with an Owner and an invited Student.

A successful push is not a successful deployment. The GitHub CI, Render image build, database readiness check, invite flow, RLS tests and smoke tests must all pass.
