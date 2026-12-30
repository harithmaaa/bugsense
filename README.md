# BugSense

**Find common Python bugs and security mistakes before you run the code.**

BugSense is a web app that checks Python code with static analysis. You paste code or upload a `.py` file, and it lists the problems it found, where they are, why they matter, and how to fix them. The code is **read, never run**.

It was built as an individual university project (Flask + SQLite backend, React + Vite frontend). It has user accounts, private scan history, a dashboard, and an admin overview that shows system totals without ever showing anyone's code.

> **Live demo: [harithma.pythonanywhere.com](https://harithma.pythonanywhere.com)**
> Create a free account and scan some code. This is a student project, so please **don't scan private or sensitive code**.
>
> **Screenshots**
>
> | Scan | Results |
> |---|---|
> | ![Scan page](docs/screenshots/scan.png) | ![Results page](docs/screenshots/results.png) |
> | **Dashboard** | **Admin overview** |
> | ![Dashboard](docs/screenshots/dashboard.png) | ![Admin overview](docs/screenshots/admin.png) |

---

## What it does

- **Scan** pasted code or an uploaded `.py` file (up to 1 MB).
- **Results** show every finding with its line, severity (High, Medium, Low), a plain-English explanation, and a suggested fix. The source panel highlights the worst line.
- **History** keeps your past scans, with search, filter and delete.
- **Dashboard** shows your totals, problems by severity, and your most common bug types.
- **Accounts** (register, log in, log out). Every scan belongs to the person who made it.
- **Admin overview** (admin accounts only) shows totals for the whole system and a downloadable CSV report. It never shows source code, file names or finding text.

## What it checks

BugSense has seven rules. Each reads the structure of the code (the Python syntax tree), so it is not fooled by comments or strings.

| Rule | Severity | What it catches |
|---|---|---|
| `hardcoded-secret` | High | Passwords, API keys or tokens written directly in the code |
| `dangerous-call` | High | Risky calls such as `eval`, `exec` and `os.system` |
| `bare-except` | Medium | `except:` that swallows every error |
| `mutable-default-argument` | Medium | Defaults like `def f(x=[])` that are shared between calls |
| `unclosed-file` | Medium | Files opened without `with` or a close |
| `identity-compare-literal` | Medium | Using `is` to compare with numbers or strings |
| `unused-variable` | Low | Variables that are assigned but never used |

The exact severity of each rule is defined in `backend/analyzer/rules/`. Adding a rule means adding one file there and one test.

## How it works

```
React (Vite, port 5173)  ──/api──▶  Flask API (port 5000)  ──▶  SQLite (bugsense.db)
                                          │
                                          └──▶ analyzer (parses code, never runs it)
```

- The frontend talks to the backend only through `/api`. Vite forwards those requests in development, so the browser sees one address and the login cookie works without extra settings.
- The analyzer parses the code into a syntax tree and walks it. Code with a syntax error is rejected with a clear message.

## Security design

This part got the most care.

| Topic | What BugSense does |
|---|---|
| Passwords | Stored only as salted hashes (Werkzeug), never as text. Minimum 8 characters. |
| Login sessions | A random token in an `HttpOnly`, `SameSite=Lax` cookie. The database stores only a **hash** of the token, so a leaked database cannot be used to log in. Sessions last 7 days. |
| Privacy between users | Every scan query includes the owner's ID. Someone else's scan looks exactly like a scan that does not exist (404, not 403). |
| Login errors | A wrong email and a wrong password give the same answer and take about the same time. |
| Rate limiting | 5 failed logins for one email from one address blocks it for 15 minutes. One address trying many emails (20 failures) is blocked, and so are more than 10 sign-ups an hour. Limits are stored in the database, so they survive restarts. Blocked requests get a `429` with a `Retry-After` header. All limits can be changed with environment variables. |
| Headers | `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` on every response, plus HSTS when `COOKIE_SECURE=1`. |
| Admin rights | Set only on the server with `make_admin.py`. There is no way to become admin through the website. |
| Admin privacy | The admin routes return totals only. Tests check that no source code, file name or password hash can appear in them. |
| CSV report | Names that start with `=`, `+`, `-` or `@` are escaped so Excel cannot run them as formulas. |
| Code safety | Uploaded code is parsed, never executed. Uploads are limited to 1 MB of UTF-8 `.py` text. |

## Run it locally (for development)

You don't need this to try BugSense, because the live demo is above. Follow these steps if you want to change the code. The `localhost` addresses below only work on your own computer.

You need **Python 3** and **Node.js**.

### 1. Backend

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The API runs at `http://localhost:5000`. Leave this window open.

> On macOS or Linux, activate with `source venv/bin/activate`.

### 2. Frontend (in a second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser (this address works only on your computer), click **Sign up**, and create an account.

### 3. Make an admin (optional)

Register an account on the website first. Then, in the `backend` folder:

```powershell
python make_admin.py you@example.com
```

Log in again and an **Admin** link appears in the top bar. To remove admin rights, add `--remove`.

## Run it as one service (production style)

In production, Flask serves the built React app and the API together, so the website and API share one address and the login cookie works without extra settings.

```powershell
cd frontend
npm run build
cd ..\backend
python app.py
```

Open `http://localhost:5000` (again, only on your computer). On a host, start it with `gunicorn --chdir backend "app:create_app()"` (see `Procfile`). It needs a place where the SQLite file survives restarts.

| Setting | Default | Purpose |
|---|---|---|
| `COOKIE_SECURE` | off | Set to `1` when the site is on HTTPS |
| `PROXY_COUNT` | `0` | Number of reverse proxies in front of the app |
| `FLASK_DEBUG` | off | Set to `1` for development only |
| `LOGIN_MAX_FAILS`, `LOGIN_IP_MAX_FAILS`, `LOGIN_WINDOW_SECONDS` | 5, 20, 900 | Login limits |
| `REGISTER_MAX`, `REGISTER_WINDOW_SECONDS` | 10, 3600 | Sign-up limit |
| `FRONTEND_DIST` | `frontend/dist` | Where the built site is |

## Deployment

The live demo runs on PythonAnywhere as one service, with these settings in its WSGI file:

```python
os.environ["COOKIE_SECURE"] = "1"   # the site is on HTTPS
os.environ["PROXY_COUNT"] = "1"     # one proxy in front of the app
```

Steps in short: clone the repo, install `backend/requirements.txt` in a virtual environment, upload the built `frontend/dist`, point the web app at `backend`, and give your own account admin rights with `python make_admin.py you@example.com`. SQLite works here because PythonAnywhere keeps its files between restarts. Hosts with a temporary disk would lose the database.

## Run the tests

```powershell
cd backend
python -m pytest -q
```

The tests cover the seven rules, the scan API, accounts (registration rules, hashing, cookies, expired and fake sessions), user isolation (user B can never read user A's scans), the admin routes (403 for normal users, no code in any admin response, CSV safety), rate limiting (lockout, reset, expiry, forged headers) and serving the built site (including attempts to read files outside it).

## Project layout

```
backend/
  app.py             Flask API and routes
  database.py        SQLite storage (users, sessions, scans, findings)
  make_admin.py      Give an account admin rights (server only)
Procfile             Start command for hosts that use one
  analyzer/          The analyzer and one file per rule
  tests/             pytest tests
frontend/
  src/
    pages/           Scan, Results, History, Dashboard, Admin, Login/Register
    components/      Layout, icons and shared pieces
    api.js           All calls to the backend
    auth.jsx         Login state and protected routes
```

## Limitations

BugSense is a learning project and I want to be clear about what it is not.

- **It is not a full security scanner.** Seven pattern-based rules will miss real bugs and sometimes flag harmless code. It does not follow data from one line to another, so it cannot find things like SQL injection.
- **Rate limiting is basic.** It is per address and per email, so someone with many addresses could still guess slowly. There are no account alerts and no CAPTCHA.
- **No email verification and no password reset.**
- **Scanned code is stored as plain text** in the database. Anyone with access to the database file can read it.
- **Check the settings when you deploy.** Debug mode is off unless `FLASK_DEBUG=1`. Over HTTPS, set `COOKIE_SECURE=1`. Behind a proxy, set `PROXY_COUNT` to the number of proxies, or every visitor looks like one address.
- **SQLite, one file.** Fine for a demo. It is not meant for heavy traffic or several servers.
- **The health score is an estimate**, calculated in the browser (100 minus points per finding). It is not a measure of code quality.
- **The admin cannot disable or delete accounts**, and the report is CSV only (no PDF).

## Possible next steps

- More rules (unsafe `yaml.load` and `pickle`, weak hashes, `assert` used for checks, `debug=True`).
- A password reset flow and email verification.
- Automated checks on every push (GitHub Actions running `pytest`).
- A hosted demo over HTTPS.

## Built with

Python, Flask, SQLite, gunicorn, pytest, React, Vite, React Router, tsparticles (login background).

## Author

Built by Merida as an individual project.
