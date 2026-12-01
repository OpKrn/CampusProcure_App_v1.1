# CampusProcure — Procurement Management System (Standalone Windows)

A staff-facing desktop application for college purchase requisitions, vendor quotations,
purchase orders and goods receipt. It runs as a **standalone native window** (pywebview)
and stores data locally on the machine.

## Run (Windows)

1. Install **Python 3.10+** from python.org (tick "Add Python to PATH").
2. Install **Microsoft Edge WebView2 Runtime** if not already present (usually installed on Windows 10/11).
3. Double-click **`run.bat`**.

`run.bat` creates `.venv`, installs dependencies, and launches the standalone desktop app.

## Optional: create desktop shortcut/icon

Run PowerShell from this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\windows\install_windows.ps1
```

This installs a per-user copy under `%LOCALAPPDATA%\CampusProcure`, creates a Desktop shortcut, and uses a local venv.

Uninstall:

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\windows\uninstall_windows.ps1
```

## Local system storage

CampusProcure stores app data in the user profile (not in the install folder):

- **Windows data dir**: `%LOCALAPPDATA%\CampusProcure\`
- **Database**: `%LOCALAPPDATA%\CampusProcure\procurement.db`
- **Secret key**: `%LOCALAPPDATA%\CampusProcure\secret.key`
- **Logs**: `%LOCALAPPDATA%\CampusProcure\logs\campusprocure.log`

Overrides:
- `CAMPUSPROCURE_DATA_DIR` - custom data directory
- `DATABASE_URL` - custom database URL
- `SECRET_KEY` - custom Flask secret

## Dev/web mode (optional)

```bash
pip install -r requirements.txt
python app.py
```

## Demo accounts
| Role      | Email                       | Password     |
|-----------|-----------------------------|--------------|
| Officer   | officer@campusprocure.demo  | Officer@123  |
| Approver  | admin@campusprocure.demo    | Admin@123    |
| Requester | ravi.menon@college.edu      | Ravi@123     |

## What is in here
```
app.py                  routes, models, seeding, local data storage config
desktop.py              standalone native window launcher (pywebview)
templates/              base shell + 13 pages
static/css/app.css      design system (tokens, components, responsive)
static/js/app.js        theme, sidebar, toasts, filters
static/manifest.webmanifest, static/sw.js, static/icons/ (PNG + icon.ico)
run.bat                 one-click standalone launch on Windows
packaging/windows/      Windows install/uninstall scripts
verify_app.py           route-level checks (44 checks)
```

## Design notes
- **One accent colour** plus semantic status colours; a **monochrome theme** is one
  toggle away (topbar tag icon), and a **dark theme** is built in.
- Desktop: persistent sidebar. Phone: slide-over menu plus a bottom tab bar.
- Tables collapse into stacked cards below 560 px, so no horizontal scrolling.
- Every icon is inline SVG — no icon font, no external request.

## Not implemented (declared in the SRS as future work)
- FR-8 attaching documents to a requisition
- GSTIN verification against the GST network (length is checked only)
- payment, invoice matching, e-mail notification
