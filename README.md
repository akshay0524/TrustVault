# TrustVault

TrustVault is a website where you can upload a file privately and share it with a specific user. You can decide whether that person can only view the file or also download it. You can manage your shared files, revoke access whenever you want, and keep track of what happens to them.

**Live site:** https://trustvault-2d8x.onrender.com

(The free tier sleeps, so the first load can take about 30 seconds.)

## What it does

- **Accounts:** users can sign up, log in, and manage their own files.
- **Upload:** files are private by default and stored in the database.
- **Share:** share a file with a user using either VIEW or DOWNLOAD permission.
- **Revoke access:** remove someone's access whenever needed. It stops working immediately.
- **Delete:** delete files that are no longer required. The audit history is kept.
- **Audit trail:** a record of uploads, shares, revokes, views, downloads, logins and denied access attempts.
- **Access control:** only the owner, the users the owner shared the file with (at the level they were given), and the admin can access a document.
- **Admin:** there is one admin account. It is created by a command from environment variables and never through signup. The admin can see every document and the full audit trail.

## About security in my project

Security was one of the main things I wanted to focus on while building TrustVault. Every document route goes through one central `get_access` check, so permissions are checked on the server before anyone can reach a file. There are no special links or tokens to remember or share. TrustVault also keeps a hash-chained, append-only audit log, where each entry is connected to the previous one, and a database trigger blocks edits and deletes. This makes unauthorised changes to the audit history easier to detect. For a more detailed explanation of the security design and its limitations, see [THREATS.md](THREATS.md).

## Run it on your own machine

Requires Python 3.12, Git, and a free Neon PostgreSQL account. The commands below are for Windows PowerShell.

1. Clone the repository and open the project folder.
2. Create and activate a virtual environment:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
3. Install the required packages:
   ```
   pip install -r requirements.txt
   ```
4. In Neon, create a project with two databases: `neondb` (for the application) and `trustvault_test` (for running tests).
5. Copy `.env.example` to `.env` and fill in the values. Keep `COOKIE_SECURE=0` for local use, because the local site runs on plain http. The `ADMIN_PASSWORD` needs 12 or more characters.
6. Create the database tables:
   ```
   flask --app app db upgrade
   ```
7. Create the admin account using `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`:
   ```
   flask --app app create-admin
   ```
8. Start the application:
   ```
   flask --app app run --debug
   ```
   Then open http://127.0.0.1:5000 in your browser.

## Run the tests

```
python -m pytest -q
```

The tests use `TEST_DATABASE_URL` to connect to the separate test database. They refuse to run if it is missing, equal to `DATABASE_URL`, or its name does not end in `_test`. A full run takes around 2 minutes because the database is hosted remotely on Neon.

## Deploy on Render

1. Push the code to GitHub.
2. In Render, create a new Web Service using your GitHub repository.
3. Use these settings:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn "app:create_app()"`
   - Health check path: `/health`
4. Add these environment variables in Render:
   - `PYTHON_VERSION` (3.12.10)
   - `SECRET_KEY`
   - `DATABASE_URL` (no quotes, no `-pooler`, and it must end with `?sslmode=require`)
5. Do **not** set `COOKIE_SECURE`, `TEST_DATABASE_URL`, `ADMIN_USERNAME` or `ADMIN_PASSWORD` on Render.
   - If `COOKIE_SECURE` is not set, the app uses a Secure session cookie, which is what we want on https.
   - The tests wipe their database, so the test database URL must never be on the live service.
   - The admin credentials are only needed once, on your own machine, to create the admin account.
6. Create the tables in the real database by running this from your own machine, with `DATABASE_URL` in `.env` pointing at Neon:
   ```
   flask --app app db upgrade
   ```
7. Create the admin account the same way, from your machine:
   ```
   flask --app app create-admin
   ```

## Project layout

- `app/`: the main application code: routes, database models and forms.
- `app/services/access.py`: document access checks and permission levels (`get_access`).
- `app/services/audit.py`: the audit log and its hash chain.
- `app/services/audit_guard.py`: the SQL for the trigger that blocks edits and deletes on the audit log.
- `app/audit_page.py`: the read-only audit page.
- `app/cli.py`: the `create-admin` command.
- `app/templates/`: the HTML pages.
- `migrations/`: database migration files.
- `tests/`: automated tests for functionality and security behaviour.
- `THREATS.md`: the ways in, how each is stopped, and the tests that prove it.
- `PROMPTS.md`: where the AI was wrong while I built this.

## Limitations

TrustVault is a project I built to explore secure file sharing, access control and audit logging. It still has limitations, and not every possible security scenario is covered. The known limitations are listed at the end of [THREATS.md](THREATS.md).

## A note about the commit history

You might notice that the first 3 commits show the author as `Your Name`, and the later ones show `akshay0524`. Both are me. I forgot to set my Git name and email before making those first commits, so GitHub shows different author names. I did not rewrite the history.
