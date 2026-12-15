# Teacher Assistant — project rules

@AGENTS.md

Uzbek alphabet: converted 2026-12-15

## What it is

Telegram bot (aiogram 3) for a Prompt Engineering teacher: the teacher writes a free-text command, the AI
(OpenRouter, default `qwen/qwen3.8-27b`) generates different questions for every student, sends them in
private chats, grades the answers (0–10 + feedback). A local dashboard (FastAPI + vanilla JS + Chart.js)
shows the stats. One Python process runs both. Full spec: `ABOUT.md`.

## Stack

Python 3.12, uv, FastAPI, aiogram 3, SQLAlchemy 2.1 async + aiosqlite (SQLite, no Docker), Alembic,
httpx, pydantic-settings. Dashboard: static HTML/CSS/JS in `app/web/` — no Node.js, no build step.

## Commands (only these)

- `uv run poe start` — migrations + bot + dashboard on http://127.0.0.1:8000
- `uv run poe dev` — same with auto-reload
- `uv run poe test` — tests
- `uv run poe lint` / `uv run poe format`
- `uv run poe check` — lint, mypy, import-linter, vulture, tests (must pass before a commit)
- `uv run poe migrate` — apply migrations; new migration: `uv run alembic revision --autogenerate -m "<msg>"`
- `uv run poe smoke-ai` — real OpenRouter call chain (~$0.001, needs `.env`; ask the user first)
- `uv run poe lint-web` — Biome for `app/web/static` (optional, needs Node.js)
- `uv run poe audit` — pip-audit

## Layout

- `app/main.py` — composition root (FastAPI app, lifespan starts bot polling and the auto-close loop)
- `app/core/` — config, db, logging, health, Uzbek alphabet helpers (hub, strictest tests)
- `app/llm/` — OpenRouter adapter + `llm_calls` usage log
- `app/students/` — groups, students, registration handlers, settings API
- `app/quizzes/` — command parsing, question generation, delivery, grading, closing
- `app/stats/` — dashboard read API
- `app/bot/` — dispatcher wiring only
- `app/web/` — dashboard page, `static/css/*.css`, `static/js/` (vanilla ES modules, no build)
- `migrations/`, `tests/<feature>/`, `scripts/smoke_ai.py`, `vulture_whitelist.py` (framework-read names)

Layers (import-linter): `main` → `bot` → `stats` → `quizzes` → `students` → `llm` → `core`.
Features use each other only through their package `__init__.py`.

## Project norms

- No dashboard auth in phase 1: the server must stay bound to loopback (`HOST` validator), keep
  `TrustedHostMiddleware` and the JSON-only write guard. Adding network access requires auth first.
- Never hold a DB transaction open across an LLM or Telegram call (SQLite has one writer).
- All AI output shown to users goes through `core.uzbek.to_new_alphabet`; search compares `normalize_uz` values.
- Student answers are untrusted: they go inside the delimited block of the grading prompt, never into the system prompt.
- Tests never call OpenRouter or Telegram: use `tests/fakes.py` (httpx `MockTransport`, fake aiogram session).
- Dashboard UI follows the user's global `frontend.md` style ("Çuqur moviy"); build DOM with `h()`/`fill()`
  from `static/js/ui.js` (textContent only, never `innerHTML` with data). CDN scripts keep a pinned version + SRI.
- No demo data in the project; visual checks use a scratch DB outside the repo.

## Skills

- `teacher-assistant-ops` (local, `.claude/skills/teacher-assistant-ops/`) — run, migrate, verify, recover.
