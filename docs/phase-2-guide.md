# Phase 2 guide: setup, testing and how it works

Commands are for Windows PowerShell, run from the `cineverse` folder. On Mac or Linux, use `source .venv/bin/activate` and `cp`.

## 1. Install the tools

- [Python 3.13](https://www.python.org/downloads/). Tick "Add python.exe to PATH" in the installer.
- [Node.js 24](https://nodejs.org/)
- Docker Desktop is optional. Only the automatic backend tests use it.

Check them with `python --version` and `node --version`.

## 2. Create the Supabase project

1. Sign up at [supabase.com](https://supabase.com), create a project, and save the database password somewhere safe.
2. Under **Authentication > URL Configuration**, set the Site URL to `http://localhost:5173` and add `http://localhost:5173/**` to the redirect URLs. Without this, links in emails open the wrong page.
3. Under **Authentication > Sign In / Providers > Email**, turn **Confirm email** off while developing. Supabase's built-in email only reaches your own project team, 2 messages an hour. Turn it on again, with a real email sender, before the site goes public.
4. Check under **Project Settings > JWT Keys** that the project uses signing keys (ECC or RSA), not the legacy secret.

## 3. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
```

If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process RemoteSigned` in the same window and try again.

Open `backend\.env` and fill in:

| Setting | Where to find it in Supabase |
| --- | --- |
| `DATABASE_URL` | **Connect** button, **Session pooler**. Replace the password placeholder. If the password has symbols such as `@` or `#`, encode them (`@` becomes `%40`, `#` becomes `%23`) |
| `SUPABASE_URL` | **Project Settings > API**, or the project's address |
| `SUPABASE_SECRET_KEY` | **Project Settings > API Keys**, the **secret** key |

These are secrets. Keep them only in this file: not in chat, not in Git, not in `web`.

```powershell
alembic upgrade head
python -m scripts.seed --demo-accounts
python -m scripts.create_admin --email admin@demo.example
uvicorn app.main:app --reload
```

The two scripts ask for a password, which stays hidden while you type. Expected: "File storage: created vendor-documents and posters", "Cities: 9 ready. Movies added: 8. Posters added: 8.", then "admin@demo.example is now an administrator". Open http://localhost:8000/api/v1/health and expect `{"status":"ok"}`. Every endpoint is listed at http://localhost:8000/docs.

## 4. Website

In a second PowerShell window:

```powershell
cd web
npm install
Copy-Item .env.example .env
npm run dev
```

In `web\.env`, set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` (the **publishable** key, which is meant for browsers). Then restart `npm run dev` and open http://localhost:5173.

## 5. Check it by hand

Use a second browser or a private window for the admin, because one browser holds one login.

| Do this | Expect |
| --- | --- |
| Log in as `customer@demo.example` | Customer home page |
| As that customer, open `/admin` and `/vendor` | Sent back to the home page |
| Log in as `vendor@demo.example` | Vendor dashboard with 4 theatres and 84 shows |
| Log in as `pending@demo.example` | Verification pending |
| Log in as the admin, then Review applications, Coral Screens, Approve | The pending page changes to the dashboard within 30 seconds |
| Register a new theatre at `/vendor/register`, with a sample PDF | Verification pending |
| As admin, open the document | It opens in a new tab. The link stops working after 5 minutes |
| Reject it with a reason | The vendor sees the reason and can send the application again |
| Suspend an approved vendor | The vendor sees Access restricted after refreshing |
| Disable a customer under Users | That customer is blocked on their next page |
| Turn off Wi-Fi | An offline message appears at the top |

## 6. Automatic tests

Website checks need no setup: run `npm test` in `web`. Expect 20 passed.

Backend tests need a throwaway database, which they wipe:

```powershell
docker compose up -d test-db
cd backend
.venv\Scripts\Activate.ps1
pytest
```

Expect 310 passed and 8 skipped. The skipped ones need Redis, as section 3 of the [Phase 5 guide](phase-5-guide.md) explains. The tests cover every vendor and admin endpoint for the wrong role, forged and expired logins, simultaneous clicks, fake documents, and the database rules against double booking and overlapping shows.

Browser tests create accounts in whichever Supabase project `.env` names, so use them only on a development project. With both servers running:

```powershell
cd web
npx playwright install chromium
$env:E2E_ADMIN_EMAIL = "admin@demo.example"
$env:E2E_ADMIN_PASSWORD = "the admin password you chose"
$env:E2E_DEMO_PASSWORD = "the demo password you chose"
npm run test:e2e
```

Expect 28 passed. They send many requests, so if you see "Too many requests", add `REQUESTS_PER_MINUTE=5000` to `backend\.env` and restart the backend.

## 7. How the important parts work

- **Login** (`backend/app/core/security.py`): Supabase checks the password and gives the browser a signed token. The backend checks the signature, then looks up the role in our own database on every request. That is why a suspension works at once.
- **Roles**: every new account is a USER. Applying as a vendor makes it a VENDOR that is still pending. Only the `create_admin` command makes an ADMIN. A role sent by the browser is ignored.
- **Vendor approval** (`backend/app/services/vendors.py`): the `TRANSITIONS` table lists the only allowed steps. The row is locked while deciding, so two admins cannot decide differently at the same moment.
- **Documents**: the backend reads the first bytes of each file to see what it really is, then stores it privately. Admins get a link that expires.
- **Website guards** (`web/src/routes/guards.tsx`): these only send people to the right page. The backend is what keeps data safe.
- **Database**: all 21 tables exist already. Browsers cannot read them directly, because row level security is on and the browser roles have no permissions.

## 8. If something goes wrong

| Message | Fix |
| --- | --- |
| "Copy web/.env.example to web/.env" | `web\.env` is missing or not filled in. Restart `npm run dev` after editing it |
| "We couldn't reach CineVerse" | Start the backend, and check that `CORS_ORIGINS` is the website's exact address |
| "Your login has expired" right after logging in | Check that both `.env` files name the same Supabase project, and that it uses JWT signing keys |
| Password authentication failed | Check the password in `DATABASE_URL`, including encoded symbols |
| "File storage is unavailable" | Check `SUPABASE_SECRET_KEY`, then run `python -m scripts.seed` again |
| Supabase does not respond after a quiet week | Free projects pause. Resume it in the Supabase dashboard |
