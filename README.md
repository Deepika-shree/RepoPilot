# RepoPilot

RepoPilot is an open-source contribution assistant for people starting to contribute. It includes a React and TypeScript frontend and a separate FastAPI backend for repository analysis, beginner issue discovery, setup guidance, and pull request preparation.

## Requirements

- Node.js 20.19+ or 22.12+ (Node.js 24 LTS is suitable)
- npm
- Python 3.10+
- Windows PowerShell

## Project layout

- `apps/web`: React, TypeScript, and Vite frontend
- `apps/api`: FastAPI routes, repository and issue search services, and GitHub REST integration
- `docs`: project documentation
- `.github`: GitHub contribution and repository configuration

The frontend and backend dependencies are managed independently. The frontend uses npm; the backend uses a Python virtual environment and `requirements.txt`.

## Windows PowerShell setup

Run each app in its own PowerShell window. Start in the repository root (`D:\projects\RepoPilot` in the default local setup).

### Frontend

```powershell
cd apps\web
Copy-Item .env.example .env
npm install
npm run dev
```

Open the Vite URL printed in the terminal, usually `http://localhost:5173`.

### Backend

In a second PowerShell window:

```powershell
cd apps\api
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --env-file .env
```

If PowerShell blocks virtual environment activation, use this command for the current window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

The API runs at `http://127.0.0.1:8000`. Check its health endpoint with:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Expected response:

```text
status
------
ok
```

The interactive API documentation is available at `http://127.0.0.1:8000/docs`.

The repository analyzer accepts URLs such as `https://github.com/psf/requests`. Its API endpoint is `GET /api/repositories/analyze?url=...` and returns current public repository details from GitHub.

The beginner-friendly issue finder searches open issues in public repositories using the `good first issue` and `help wanted` labels. It can narrow results by language, sorts by most recently updated, and loads additional result pages on request. Pull requests are excluded. Its API endpoint is `GET /api/issues/search` with repeated `labels` query parameters, for example `?labels=good-first-issue&labels=help-wanted&language=Python&page=1`. GitHub Search provides at most 1,000 results per query, so pagination stops at that limit.

The repository setup guide retrieves the root README from GitHub and organizes documented prerequisites, installation steps, configuration, run instructions, and tests. It supports Markdown, reStructuredText, plain text, and AsciiDoc, preserves commands for copying, and marks undocumented sections explicitly. Its API endpoint is `GET /api/repositories/setup-guide?url=...`.

The pull request preparation assistant retrieves a public issue and uses its actual title and link in an editable PR description draft. Unknown implementation and testing details remain placeholders. Its readiness checklist only reports the boxes the contributor selects; it does not verify code. The API endpoint is `GET /api/pull-request-prep/issue` and accepts either `issue_url` or `repository_url` with `issue_number`.

## Backend tests

From `apps\api`, install the development test dependency and run the offline tests:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

From `apps\web`, run the focused frontend interaction test and production build:

```powershell
npm test
npm run build
```

The suite also includes opt-in live checks for repository details, beginner issue search, README setup extraction, and pull request preparation from a real issue:

```powershell
$env:REPOPILOT_RUN_LIVE_GITHUB_TESTS = "1"
python -m pytest tests\test_live_github.py tests\test_live_issues.py tests\test_live_setup_guide.py tests\test_live_pull_request_prep.py
Remove-Item Env:REPOPILOT_RUN_LIVE_GITHUB_TESTS
```

## Configuration

Copy each `.env.example` to `.env` for local configuration. The `.env` files are ignored by Git. Vite reads frontend variables prefixed with `VITE_`; the backend reads its settings from the process environment and Uvicorn loads the local `.env` file for development. An optional `GITHUB_TOKEN` can be set only in `apps\api\.env` to raise GitHub's unauthenticated API rate limit; it is never sent to the frontend.

## Development status

All four RepoPilot features are implemented: repository analysis, beginner-friendly issue discovery, README-based setup guidance, and pull request preparation.
