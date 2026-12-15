---
name: teacher-assistant-ops
description: Run, migrate, verify and recover the Teacher Assistant bot + dashboard (local SQLite, OpenRouter, Telegram polling). Use when starting the app, adding a migration, checking AI output quality, or diagnosing "bot not answering", config or database errors.
---

# Teacher Assistant operations

## Run

- `uv run poe start` — validates `.env`, applies migrations, starts bot polling + dashboard on http://127.0.0.1:8000.
- `uv run poe dev` — same with auto-reload.
- Never point a preview run at the real `.env`: start from another folder with fake env vars and a scratch
  `DATABASE_URL` (a bad-format `TELEGRAM_BOT_TOKEN` keeps polling off, the dashboard still works).

## Verify

- `uv run poe check` before every commit.
- `uv run poe smoke-ai` — one real OpenRouter chain (~$0.001); needs a filled `.env`. Ask the user before running it.
- `GET /api/health` → `bot: error` + `bot_error` tells what is wrong with the Telegram token.

## Migrations

1. Change models in `app/<feature>/models.py`.
2. `uv run alembic revision --autogenerate -m "<what changed>"` (uses `DATABASE_URL`; point it to an empty scratch DB
   upgraded to head to get a clean diff).
3. Read the generated file; SQLite needs batch mode (already on in `migrations/env.py`).
4. `tests/core/test_migrations.py` fails if models and migrations drift.

## Common failures

| Symptom | Cause | Fix |
|---|---|---|
| "Invalid configuration: - X: Field required" | `.env` missing a value | user fills `.env` (never read it yourself) |
| Bot silent, dashboard banner "token" | wrong `TELEGRAM_BOT_TOKEN` | new token from @BotFather |
| "AI hozir javob bermadi" | OpenRouter 401/402/5xx | `smoke-ai`; check key, balance, `OPENROUTER_MODEL` |
| "database is locked" | a transaction held across an await of LLM/Telegram | keep DB sessions short (see `app/quizzes/flow.py`) |
| Teacher command treated as an answer | sender ID not in `TEACHER_TELEGRAM_IDS` | add ID, restart |

## Recover

- The database is `data/app.db` (+ `-wal`, `-shm`). Back up by copying all three while the app is stopped.
- An active session survives restarts; the auto-close loop closes it after `QUIZ_AUTO_CLOSE_MINUTES`.
