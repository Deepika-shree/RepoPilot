# RepoPilot

### From finding a repository to making your first contribution.

RepoPilot is an open-source contribution assistant designed to make contributing to GitHub projects less intimidating, especially for developers making their first open-source contribution.

Finding a suitable repository is only the beginning. Understanding its codebase, discovering beginner-friendly issues, setting up the development environment, and preparing a pull request can be overwhelming.

RepoPilot brings these steps together in one place, helping contributors move from repository discovery to pull request preparation.

---

## Overview

**The problem**

Getting started with open source often involves navigating multiple GitHub pages, reading lengthy documentation, searching through issues, understanding unfamiliar setup instructions, and figuring out how to prepare a meaningful pull request.

For beginners, these steps can become barriers to making their first contribution.

**The solution**

RepoPilot simplifies this journey through four integrated tools:

- Analyze public GitHub repositories.
- Discover beginner-friendly issues.
- Extract documented project setup instructions.
- Prepare structured pull request descriptions.

The goal is simple: help developers spend less time figuring out where to start and more time contributing.

---

## Features

### 01. Repository Analyzer

Understand a repository before investing time in contributing.

- Analyze public GitHub repositories using their URLs.
- View repository owner, description and programming language.
- Explore stars, forks and open issue counts.
- View repository creation date.
- Access the original GitHub repository directly.

### 02. Beginner-Friendly Issue Finder

Find real open-source issues that are suitable for getting started.

- Search issues labelled `good first issue`.
- Search issues labelled `help wanted`.
- Search using either label.
- Filter by programming language.
- Sort results by recent updates.
- Load additional results through pagination.
- Open the original GitHub issue directly.

Pull requests are excluded from issue results.

### 03. Repository Setup Guide

Understand how to get a project running using its existing documentation.

- Retrieve README content from public GitHub repositories.
- Extract documented prerequisites and dependencies.
- Organize installation and configuration instructions.
- Identify development and testing commands.
- Preserve original commands and their README context.
- Copy individual commands.
- Clearly identify sections that are not documented.

The extraction process is rule-based. It does not invent missing setup instructions.

### 04. Pull Request Preparation Assistant

Prepare a structured pull request before submitting your contribution.

- Retrieve issue information from public GitHub repositories.
- Accept issue URLs or repository URLs with issue numbers.
- Generate an editable pull request description.
- Organize the description into useful sections.
- Provide a contribution readiness checklist.
- Track checklist progress based on user selections.
- Copy the prepared description.

The assistant prepares PR content but does not automatically submit pull requests or verify that checklist items have actually been completed.

---

## How RepoPilot Works

The four features follow a natural open-source contribution workflow.

```text
       REPOSITORY DISCOVERY
                |
                v
       REPOSITORY ANALYSIS
                |
                v
       ISSUE DISCOVERY
                |
                v
       PROJECT SETUP
                |
                v
       PULL REQUEST PREPARATION
                |
                v
       READY TO CONTRIBUTE
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| API Integration | GitHub REST API |
| Frontend Testing | Vitest |
| Backend Testing | pytest |
| Version Control | Git, GitHub |

---

## Architecture

RepoPilot follows a frontend-backend architecture with separated API, service and integration layers.

```text
RepoPilot
|
+-- Frontend
|   |
|   +-- React
|   +-- TypeScript
|   +-- Vite
|   |
|   +-- Repository Analyzer
|   +-- Issue Finder
|   +-- Setup Guide
|   +-- PR Preparation
|
+-- Backend
    |
    +-- FastAPI
    |
    +-- API Routes
    |
    +-- Services
    |   +-- Repository Analysis
    |   +-- Issue Search
    |   +-- Setup Extraction
    |   +-- PR Preparation
    |
    +-- GitHub Integration
         |
         +-- GitHub REST API
```

The frontend communicates with the FastAPI backend. GitHub API requests and optional authentication are handled on the backend, keeping credentials out of frontend code.

---

## Project Structure

```text
RepoPilot/
|
+-- apps/
|   |
|   +-- web/
|   |   +-- src/
|   |       +-- app/
|   |       +-- components/
|   |       +-- features/
|   |       +-- lib/
|   |       +-- styles/
|   |
|   +-- api/
|       +-- app/
|       |   +-- api/
|       |   +-- core/
|       |   +-- integrations/
|       |   +-- services/
|       |
|       +-- tests/
|
+-- docs/
|
+-- .github/
|
+-- README.md
```

---

## Getting Started

### Prerequisites

Make sure you have the following installed:

- Node.js and npm
- Python 3
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Deepika-shree/RepoPilot.git
cd RepoPilot
```

### 2. Set up the backend

Navigate to the API directory:

```bash
cd apps/api
```

Create a virtual environment:

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create the environment file:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload --env-file .env
```

The backend should now be available at:

- API: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

### 3. Set up the frontend

Open a second terminal:

```bash
cd apps/web
```

Install dependencies:

```bash
npm install
```

Create the frontend environment file:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Start the development server:

```bash
npm run dev
```

Open the local URL displayed by Vite, usually:

http://localhost:5173

---

## Environment Configuration

RepoPilot uses environment variables to configure the application.

Refer to the following example files:

- `apps/api/.env.example`
- `apps/web/.env.example`

Copy these files to `.env` and configure the values required by the application.

An optional GitHub token can be configured on the backend to help with GitHub API rate limits.

**Never commit actual `.env` files, access tokens, or credentials.**

---

## Running Tests

### Backend tests

From `apps/api`, activate the virtual environment and run:

```bash
python -m pytest
```

Optional live GitHub API tests can be enabled using:

```powershell
$env:REPOPILOT_RUN_LIVE_GITHUB_TESTS="1"
python -m pytest
```

### Frontend tests

From `apps/web`, run the test command configured in `package.json`.

### Production build

```bash
npm run build
```

---

## Limitations

- GitHub API rate limits apply to repository analysis, issue search and README retrieval.
- GitHub Search API limits results to a maximum of 1,000 per query.
- README extraction is rule-based; unusual documentation structures may not be fully recognized.
- Setup instructions not documented in a README are not fabricated.
- Pull request readiness is based on user-selected checklist items, not automatic code verification.
- The application currently focuses on public GitHub repositories.

---

## Contributing

Contributions, suggestions and improvements are welcome.

If you would like to contribute:

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run the relevant tests.
5. Submit a pull request with a clear description.

Please read [CONTRIBUTING.md](.github/CONTRIBUTING.md) before submitting contributions.

---

## Project

**RepoPilot** is being developed as an open-source contribution assistant.

The project aims to make the open-source contribution process more approachable, structured and accessible to developers at every experience level.

If you find the project useful, consider giving the repository a star and sharing it with other developers.

**Repository:** https://github.com/Deepika-shree/RepoPilot

---

*Built to make the first contribution a little less intimidating.*