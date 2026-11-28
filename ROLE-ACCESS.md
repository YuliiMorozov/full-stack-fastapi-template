# Role-based access

| Role | Profile | Users | Metrics |
| --- | --- | --- | --- |
| Admin | Own profile | Read, create, update, delete | Read |
| Manager | Own profile | Read | Read |
| Member | Own profile | Own record | — |

Existing item permissions still apply. An administrator cannot delete, deactivate, or demote their own account. Administrative writes and account deletion share a transaction lock. After acquiring it, the backend reads the actor's current role again. The edit form sends only changed fields and rejects updates to access fields when those fields changed since the form opened.

JWTs identify users. The backend reads the current role and active status from PostgreSQL on every request. The protected screens recheck access while open and drop protected data on loss of access. Reactivation allows an unexpired token to work again.

## Run locally

Use the standard setup in `development.md` with a disposable local database. After migrations, run the demo seed from `backend/`:

```bash
FASTAPI_ENV=development uv run python -m app.seed_demo
```

The command prints the credentials for one account per role. It stops on an existing demo email and leaves existing accounts intact.

## Test

Apply migrations as in `development.md` before running pytest. Use a disposable test database, since the existing pytest teardown clears users and items.

```bash
cd backend
FASTAPI_ENV=development uv run pytest -q
```

With the local backend running in development mode, run the browser tests from `frontend/` with Playwright Chromium installed:

```bash
bunx playwright test tests/admin.spec.ts tests/roles.spec.ts
```

## Apply to an existing database

Back up PostgreSQL and stop the old backend before upgrading. Run `alembic upgrade head`, then start the new backend. The role migration converts legacy superusers to Admins, everyone else to Members, and leaves accounts, active flags, and items intact. The old backend expects the removed `is_superuser` column, so use the same maintenance sequence for a rollback. A schema rollback maps Managers to ordinary users and discards pending account emails.

When SMTP is configured, creating an account queues a setup email in the same transaction. Workers wait for activation, retry delivery failures with backoff, and omit the initial password. SMTP delivery is at least once because a process can stop after the mail server accepted a message and before the queue entry was removed.
