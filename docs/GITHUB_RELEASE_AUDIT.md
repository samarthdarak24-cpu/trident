# AIGuard — GitHub Release Audit

**Date:** 2026-12-15  
**Repository:** `https://github.com/samarthdarak24-cpu/trident.git`  
**Branch:** `master`

## 1. Secret & `.gitignore` Audit
- `.gitignore` excludes `.env`, `*.local`, `.venv/`, `.venv-agt/`, `node_modules/`, `client/dist/`, `server/data/`, `backend/data/`, `/data/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`.
- `git ls-files` confirmed only `.env.example` and `backend/.env.example` are tracked; `.env` is untracked and ignored.
- `git grep` across tracked files for `sk-or-v1-`, `AIzaSy`, `ghp_`, `re_`, and `AQ.Ab8RN` returned **zero matches**.
- All production secrets (`OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `RESEND_API_KEY`, `ENCRYPTION_KEY`, `ANCHOR_KEY`, `DATABASE_URL`) are stored exclusively in Render, never in Git.

## 2. Key Commits Pushed for Render Deployment
- `784b7ca` — `render: normalize psycopg DATABASE_URL and enable cross-site session cookies`
- `a64f658` — `render.yaml: set assigned Render URLs for aiguard-web and aiguard-api`
- `d91c084` — `backend: harden PostgreSQL advisory locks for audit chain and run events`
- `babed7a` — `fix(orchestrator): bound execution_steps fields to PostgreSQL VARCHAR limits`

## 3. Source Completeness
- Frontend (`client/`), backend (`backend/app/`), Alembic migrations (`backend/migrations/`, head `f1a2b3c4d5e6`), tests (`backend/tests/`), Docker (`backend/Dockerfile`), and Render Blueprint (`render.yaml`) are all tracked and up to date on `origin/master`.
