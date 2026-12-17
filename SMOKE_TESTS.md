# CareerOS Academy — deployment smoke tests

Run these checks against a staging environment before inviting a real student.

## A. Deployment and security headers

- [ ] `/api/health` returns `status=ok` and configured Supabase state.
- [ ] `/api/health/ready` returns `status=ready` and `database=connected`.
- [ ] HTTPS certificate is valid.
- [ ] Responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, CSP and HSTS in production.
- [ ] `/api/docs` is not exposed in production.
- [ ] `.env` and secret keys are absent from GitHub source and browser bundles.

## B. Owner bootstrap

- [ ] Create/confirm the user matching `CAREEROS_OWNER_EMAIL` in Supabase Auth.
- [ ] Sign in successfully.
- [ ] First bootstrap creates one Owner workspace.
- [ ] Eight bundled Course Packages seed once; repeated bootstrap does not duplicate versions, modules, lessons, or enrollments.
- [ ] Owner Panel is visible.

## C. Student invitation

- [ ] Owner sends an invitation to a test email address.
- [ ] Supabase sends the confirmation/invitation email through configured SMTP.
- [ ] Invitation link opens `/auth/callback` on the deployed host.
- [ ] Student sets a password and can sign in.
- [ ] Email confirmation activates the pending membership and enrolls the Student in currently published versions.
- [ ] Expired invitation is not accepted; public sign-up remains disabled.
- [ ] Student cannot access Owner endpoints.

## D. Learning flow

- [ ] Student sees only published courses for which they have an active enrollment.
- [ ] First lesson is unlocked; next lesson stays locked until prior lesson is completed.
- [ ] A checkpoint answer is checked on the server; answer keys are not present in the browser response.
- [ ] Incorrect answer is recorded but does not award XP or unlock the block.
- [ ] Correct answer awards XP once; duplicate submit does not double-award XP.
- [ ] Reload/re-login preserves attempts, notes, drafts, submissions and progress.
- [ ] Student cannot complete a lesson before all required block conditions are met.
- [ ] Course exam remains unavailable until required lessons are completed; pass threshold follows the published course version.

## E. Practice tools

- [ ] SQL Lab loads only the course's educational dataset.
- [ ] SQL Lab rejects DML/DDL/multiple statements and times out expensive queries.
- [ ] SQL grader compares the backend result against protected expected output; production Supabase is never attached to the sandbox.
- [ ] BPMN Modeler opens, supports edit/undo/redo/export, saves a draft and structurally validates submitted XML.
- [ ] bpmn.io attribution remains visible.
- [ ] Submitted open-ended work appears in Owner Panel; unsent drafts and private notes do not.

## F. Tenant and access isolation

- [ ] Student A cannot request Student B's notes, attempts, submissions or progress.
- [ ] A Student cannot read a different organization's course version even if its UUID is known.
- [ ] Owner cannot access another organization's records.
- [ ] Published course versions and child content cannot be changed in place; new package version is required.
- [ ] Browser client cannot directly write grades, XP, mastery, course publication or invitations.

## G. Course package workflow

- [ ] Import a valid ZIP as draft.
- [ ] Invalid schema, path traversal, duplicate files, missing private resource and checksum mismatch are rejected.
- [ ] Preview uses learner-visible content and never exposes protected keys/model solutions.
- [ ] Publish makes a version immutable and enrolls active members.
- [ ] Re-import/retry after an interrupted request is idempotent and does not create duplicates.

## H. Restore / reliability

- [ ] Export PostgreSQL data before production use.
- [ ] Perform a database restore drill in a separate staging project.
- [ ] Verify state persists after a Render redeploy/restart.
- [ ] Confirm logs contain no passwords, invite tokens, access tokens, or secret keys.


## Automated browser coverage

The GitHub Actions browser suite runs the React application in Chromium against a deterministic mock of Supabase Auth and the CareerOS API. It covers:

- Private sign-in and invited-user password validation (public sign-up remains disabled).
- Course roadmap locking/unlocking and dashboard Continue behaviour.
- Incorrect and correct true/false attempts, matching, ordering, multi-select and single-choice checkpoints.
- Practical draft/submission, protected model-solution request, notes reload and lesson completion gates.
- Real browser SQL Web Worker execution with an isolated PGlite dataset, plus mocked authoritative server grading.
- BPMN Modeler initialisation, XML export and mocked structural validation.
- Final exam availability and submission, plus responsive overflow checks at 1440, 1024, 768 and 390 CSS pixels.

Latest automated run: **3/3 Playwright tests passed** on commit `4e1d6acf032bf719668d1a9a0c5045f592c71441` (GitHub Actions run 50049970162). The actual SQL Worker loaded PGlite, ran the sample SELECT and received the grader result. The BPMN Modeler initialised and exported XML. All four viewport checks passed without horizontal overflow.

These are browser integration tests with mocked network dependencies. They do **not** prove live Supabase Auth, SMTP invitation delivery, real PostgreSQL persistence, RLS or production deployment. Notes/progress reload in this suite use deterministic in-memory fixtures. Keep sections A–H above pending until the same scenarios pass against a separate staging Supabase project and deployed staging URL.
