# TrustVault

**A small note about the commit history:** You might notice that some of the earlier commits(To be precise, the first 3 commits) are shown under `Your Name` and others under `akshay0524`. Both are mine. I forgot to update my Git username and email configuration before making those commits, so GitHub shows different author names. All those commits were made by me.

TrustVault is a website where you can upload a file securely and share it with one specific person. You can decide whether that person can only view the file or download it. You can also manage your shared files, revoke access whenever you want, and keep track of what happens to them.

**Live site:** https://trustvault-2d8x.onrender.com

(The free tier sleeps, so the first load can take about 30 seconds.)
1.WHAT IT DOES

a.Accounts: Users can register, log in, and manage their own files.
b.Upload: Upload files and store them securely.
c.Share: Share a file with one person using either VIEW or DOWNLOAD permission.
d.Revoke access: Remove someone's access whenever needed.
e.Delete: Delete files that are no longer required.
f.Audit trail: Keep a record of important actions performed on documents, including access attempts and sharing activity.
g.Access control: Only the owner and the person who has been given permission can access a document.

2.ABOUT SECURITY IN MY PROJECT
Security was one of the main things I wanted to focus on while building TrustVault. Every document-related route goes through one central get_access check, so permissions are checked before allowing someone to access a file. Users don't need to remember or share special links or tokens to access documents. TrustVault also maintains a hash-chained, append-only audit log, where each new entry is connected to the previous one. This makes unauthorised changes to the audit history easier to detect. For a more detailed explanation of the security design and its limitations, check THREATS.md.
Run it on your own machine
Requires Python 3.12, Git, and a free Neon PostgreSQL account.

1. Clone the repository and open the project folder.
2. Create and activate a virtual environment:
   python -m venv .venv
   .venv\Scripts\Activate.ps1
3. Install the required packages:
   pip install -r requirements.txt
4. In Neon, create a project with two databases: neondb (for the application) and trustvault_test (for running tests).
5. Copy .env.example to .env and fill in the required environment variables.
6. Create the database tables:
   flask --app app db upgrade
7. Create the admin account using ADMIN_USERNAME and ADMIN_PASSWORD from .env:
   flask --app app create-admin
8. Start the application:
   flask --app app run --debug
   Open http://127.0.0.1:5000 in your browser.
   Run the tests
   python -m pytest -q
   The tests use TEST_DATABASE_URL to connect to the separate test database. A full test run takes around 2 minutes because the database is hosted remotely on Neon.
   Deploy on Render
9. Push the code to GitHub.
10. In Render, create a new Web Service using your GitHub repository.
11. Use the following settings:
    - Build command: pip install -r requirements.txt
    - Start command: gunicorn "app:create_app()"
    - Health check path: /health
12. Add these environment variables in Render:
    - PYTHON_VERSION (3.12.10)
    - SECRET_KEY
    - DATABASE_URL
13. Do not set COOKIE_SECURE, TEST_DATABASE_URL, ADMIN_USERNAME, or ADMIN_PASSWORD on Render. The test database is only needed when running tests, while the admin credentials are used to create the initial admin account from your local machine. The cookie setting should be handled by the application's deployment configuration.
14. Create the tables in the production database by running the following command from your own machine, with DATABASE_URL in .env pointing to Neon:
    flask --app app db upgrade
15. Create the admin account in the same way, by running the following command locally:
    flask --app app create-admin
    Project layout

a.app/: Contains the main application code, including routes, database models, and forms.
b.app/services/: Contains the core services used by the application.
c.access.py: Handles document access checks and permission validation.
d.audit.py: Handles the audit log and its hash-chain functionality.
e.migrations/: Contains database migration files used to manage changes to the database structure.
f.tests/: Contains automated tests for checking application functionality and security-related behaviour.

3.LIMITATIONS OF MY PROJECT
TrustVault is a project that I built to explore secure file sharing, access control, and audit logging. It still has some limitations, and not every possible security scenario is covered.
For the details of the known limitations, assumptions, and security considerations, see the end of THREATS.md
