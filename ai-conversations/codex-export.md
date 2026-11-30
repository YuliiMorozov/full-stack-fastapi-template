# read the task in this folder and implement it in the existing…

> read the task in this folder and implement it in the existing fastapi template
>
> keep the template structure. use the existing api dependencies and alembic. write comments in english and only add them when they explain a decision
>
> rpelace the superuser flag with a role. old superusers become admins and other users become members. keep active status and item ownership. a manager can reads users and metrics but cannot edit users. a member can edit their own profile. keep the user id in jwt and read the role from the databse for each request. check direct links in the frontend too. add simple metrics and a way to test all three roles

<details><summary>3 previous messages</summary>

> I’ll open the task and inspect the template first. I’ll look at the user model, the existing checks in the API and frontend, and how the current Alembic migrations handle existing records.
>
> I found the assignment and the FastAPI checkout. Right now the users routes and the admin page both depend on `is_superuser`. The token already contains the user ID, and the backend already loads the user from the database on each authenticated request. I’ll keep that flow and check the new role where the code currently checks the superuser flag. I’ll update those checks and add tests for the role rules and migration.
>
> The role model and migration are in place. The backend routes and the frontend now use the new access rules. I’m running the focused backend tests before checking the UI.
</details>

Implemented the first pass of role-based access in the existing FastAPI template. The new roles use the project’s current authentication and database setup.

### Roles and API

| Role | Access |
| --- | --- |
| Admin | Read users and metrics, create and edit accounts, and manage user access |
| Manager | Read users and metrics, and update their own profile |
| Member | Read and update their own profile, and use their existing items |

The backend makes the access decision in [`backend/app/api/deps.py`](./backend/app/api/deps.py). The JWT still identifies the user by ID. Each authenticated request loads the current role and active status from PostgreSQL, so the API uses current permissions even with a token issued before a role change. An active user who lacks permission gets `403`. A deactivated account cannot keep using the API through an existing token.

The users routes have separate checks for reads and administrative writes. Registration and profile updates keep their existing separate request models. The role is set through the administrative API. The existing Items routes keep their ownership rules. The new checks give Admin the access the old template gave a superuser.

### Database migration

The [Alembic migration](./backend/app/alembic/versions/b7c2d4e8f1a3_replace_is_superuser_with_role.py) adds the role, maps existing superusers to Admin, and maps the remaining users to Member. No account becomes Manager during the upgrade. The migration keeps account IDs, passwords, active flags, and item ownership. A downgrade maps Admin back to the superuser flag. The other roles become ordinary users under the old schema.

### Frontend

The sidebar shows Users and Metrics for Admin and Manager. The Users page shows account actions to Admin and a read-only list to Manager. Direct navigation runs the same access check as opening the page through the sidebar, so hiding a link is only one part of the UI behavior.

I added a small Metrics endpoint that counts users and groups them by role. The template already created the first administrator during initialization. The new development-only seed command provides separate accounts for trying all three roles locally.

### Verification

The focused backend tests passed on a clean schema. I checked user reads, write permissions, profile updates, and the response after a role change with an existing token. The remaining checks are an Alembic upgrade on a database with old users and Items, and a full browser run that changes a user’s role while a restricted page is already open.

> run the tests on a separete postgres instance. use a new database and port. do not use the current database

<details><summary>1 previous message</summary>

> I’ll start a separate PostgreSQL instance and use a disposable database for the tests. I’ll also put old users and items into a second test database before running the migration.
</details>

> unit tests and api tests is not enough. do protected pages work with direct links? log in as admin, manager and member in the browser and check each role

> change a manager to member while metrics is open. check the same session. also test creating and editing a user from the admin page

<details><summary>3 previous messages</summary>

> The migration on the populated database passed. The existing admin kept access, the disabled account stayed disabled, and the item still has the same owner. The browser got through login, but one test helper still tried the default API port. I’ll point the browser runner and its API helper at the same isolated backend and rerun.
>
> The Manager can open both pages, but Metrics can stay visible after the role changes. I also found that saving an edit form can send back its older role and active values when the admin only changed the name. I’m fixing the open page and the save request separately.
>
> The browser now leaves the restricted page after a demotion. The edit form only sends the fields the admin changed. I’m rerunning the tests with those fixes and checking parallel administrative updates in PostgreSQL.
</details>

The migration, API checks, and browser scenarios passed on the isolated setup.

### What the browser run confirmed

- An Admin can create a user, assign a role, and edit the account.
- A Manager can open Users and Metrics directly and gets no account-management actions.
- A Member is redirected away from protected pages and can still update their own profile.
- A Manager who is demoted while Metrics is open is redirected during the same session.

### Fixes from the test run

1. Protected pages refresh the current user and clear restricted data when access is lost.
2. The edit form sends the fields that changed. The backend checks the access snapshot before applying changes to the role or active flag.
3. Administrative writes share a transaction lock. The backend checks the acting administrator again after taking the lock.
4. The browser test for editing a user now checks the row for the email it created. Other users with the same display name no longer affect the assertion.

The temporary backend and database are stopped. The tests and migration fixtures are in the repository so the same checks can be repeated.

> where are the run steps for this task? put the run and test commands in a separate readme

<details><summary>1 previous message</summary>

> I’ll put the role matrix, local setup, test commands, and migration steps in `ROLE-ACCESS.md`.
</details>

> keep the main readme from the original repo. do not link to the new file from it. keep the release notes the same as the original

> why is the acess lock in the users route? move it to a service. add retries for account emails in a separate service. keep the request models in the existing models file

The main README and release notes now match the template. The access lock now lives in its own service. The template sent account emails inline. The new queue lets the email service retry failed deliveries. The route handlers still own the HTTP response and transaction boundary.

> the add and edit forms use the same role select. put it in one component

> the migraiton comment still has a date and repeats the id. leave one short line about what the migration does

> check the other files too. remove comments that repeat the code. run the tests after the cleanup

<details><summary>2 previous messages</summary>

> I’ll keep one short description per new migration and remove comments that repeat a name or an assertion. I’ll regenerate the API client without boilerplate JSDoc so those comments stay gone on the next generation.
>
> The Add and Edit forms now share a role selector. The migration headers are down to one line each, and Alembic still resolves the chain. The generated SDK and types have the same code with the repetitive JSDoc removed. I’m checking the final build and test run.
</details>

Finished the cleanup and verified the final FastAPI changes.

### Files to review

- [`ROLE-ACCESS.md`](./ROLE-ACCESS.md) has the role table, local run commands, tests, and the upgrade and rollback procedure.
- [`backend/app/services/user_access.py`](./backend/app/services/user_access.py) contains the shared lock. [`backend/app/services/account_email.py`](./backend/app/services/account_email.py) handles queued account emails.
- [`frontend/src/components/Admin/UserRoleSelect.tsx`](./frontend/src/components/Admin/UserRoleSelect.tsx) is shared by Add and Edit User.

The main README and release notes match the original template. The original migration IDs are intact. The new migration headers contain just their purpose.

### Verification

The full run completed with **82 backend tests and 63 Playwright checks passing**, including browser login, a role change while a protected page is open, and the migration with old database rows. The frontend build, Ruff, and mypy also passed. The browser checks ran against the local backend and a separate PostgreSQL database.

For a database that already runs the old backend, use the upgrade sequence in `ROLE-ACCESS.md`. It calls out when to stop the old backend and when to apply the migration.

> are the ALL new tests in the repo? are there tests besides unit tests i see?

Yes. The template already had pytest and Playwright. The new coverage includes [API role checks](./backend/tests/api/routes/test_roles.py) against PostgreSQL, an [Alembic upgrade and downgrade test](./backend/tests/migrations/test_user_role.py) with existing users and an item, and a browser test for a Manager losing access while Metrics is open. That browser test is in [`frontend/tests/roles.spec.ts`](./frontend/tests/roles.spec.ts).

> check file integrity before you finish. compare unchanged code with the original and check the indnetation. check that no files were cut off

Checked the final files against the original template and compared the unpacked sources with the ZIP.

- **File integrity.** Every FastAPI source file in the delivery folder has a matching archive entry with identical bytes. The archive passed its integrity check.
- **Unchanged code.** I compared the modified code files with the baseline and looked for blocks where the only difference was indentation. I found no standalone indentation-only changes. Files with no content changes match the original bytes, including their line endings.
- **Git check.** `git diff --check` passed. The original README and release notes also match the baseline.

The source ZIP contains the code and tests checked above. The local comparison and the review notes stay outside the delivery.
