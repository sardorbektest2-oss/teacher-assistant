# Teacher Assistant — technical spec (master prompt)

Use this file to understand or rebuild the project from scratch.

## Purpose and users

- **Teacher** (one person in phase 1, identified by Telegram ID): a Prompt Engineering teacher in Uzbekistan who,
  during a lesson, writes a free-text command to a Telegram bot, e.g.
  "Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering" (= give every student 3 easy questions).
- **Students**: open the bot, press `/start`, type their name, then answer the questions they receive.
- The AI (OpenRouter, default `qwen/qwen3.8-27b`) parses the command, writes **different questions for every
  student**, grades each answer 0–10 with short feedback. A local web dashboard shows statistics.
- Must run after `git clone` with only `uv` installed: no Docker, no database server, no Node.js.

## Architecture

One Python process (`python -m app`):
- **FastAPI** serves the dashboard API (`/api/...`) and the static dashboard page (`/`, `/static/...`).
- The FastAPI **lifespan** starts two background tasks: aiogram **long polling** and the **auto-close loop**
  (every 30 s closes sessions older than `QUIZ_AUTO_CLOSE_MINUTES`).
- **SQLite** file `data/app.db` (WAL, foreign keys on, busy_timeout 5 s) via SQLAlchemy 2.1 async + aiosqlite.
  Alembic migrations run automatically on start.
- DB transactions are never held open across an LLM or Telegram call (SQLite has a single writer).

Module layers (enforced by import-linter; features talk only through package `__init__`):

```
app.main → app.bot → app.stats → app.quizzes → app.students → app.llm → app.core
```

| Package | Role |
|---|---|
| `app/core` | `config` (pydantic-settings, startup validation), `db` (engine, `UtcDateTime`, `enum_column`, migrations), `health`, `logging`, `security` (local guards), `uzbek` (alphabet helpers), `clock` |
| `app/llm` | `OpenRouterClient.complete_json(request, OutputModel)`: strict JSON-schema structured output, retries, concurrency limit, usage recording into `llm_calls` |
| `app/students` | groups, students, registration bot handlers, settings API |
| `app/quizzes` | command parsing, question generation, delivery, answer intake, grading, closing, bot handlers |
| `app/stats` | read-only dashboard API |
| `app/bot` | builds the aiogram `Dispatcher` (students router first, then quizzes), polling wrapper |
| `app/web` | `index.html`, `static/css/*.css`, `static/js/*.js` (vanilla ES modules, no build) |

## Technologies (versions pinned in `uv.lock`)

Python 3.12, uv 0.13, aiogram 3.34, FastAPI 0.168 (`fastapi[standard]`, uvicorn), Pydantic 2.14,
pydantic-settings 2.16, SQLAlchemy 2.1 (asyncio) + aiosqlite 0.22, Alembic 1.20, httpx 0.29.
Dev: pytest 9 (anyio), pytest-cov, ruff, mypy (strict), import-linter, vulture, poethepoet, pip-audit.
Dashboard (CDN, pinned + SRI): Chart.js 4.6.2, Lucide 1.84.0, Inter font (Google Fonts). Optional JS lint: Biome 2.6.11 via `npx`.

## Data model

All timestamps are timezone-aware UTC in Python (`UtcDateTime` stores naive UTC in SQLite).
Enums are stored as their string values (`native_enum=False`).

| Table | Columns | Constraints |
|---|---|---|
| `groups` | id, name (≤64), is_default (bool), created_at | name unique; exactly one default group "Umumiy", created on startup if missing |
| `students` | id, telegram_id (bigint), full_name (≤100), name_search (≤100, `normalize_uz(full_name)`), group_id → groups, joined_at | telegram_id unique; FK RESTRICT |
| `quiz_sessions` | id, group_id → groups (null = everyone), audience (display name snapshot), teacher_chat_id, teacher_command (raw text), topic (≤200), difficulty (`easy`/`medium`/`hard`), questions_per_student, status (`draft`/`active`/`closed`/`cancelled`), model, progress_message_id, created_at, started_at, closed_at | FK SET NULL; index on status, created_at |
| `questions` | id, session_id → quiz_sessions, student_id → students, position (1..N), subtopic, text, sent_at | unique(session_id, student_id, position); FK CASCADE |
| `session_participants` | id, session_id, student_id, current_position, status (`in_progress`/`done`/`unreachable`), started_at, finished_at | unique(session_id, student_id) |
| `answers` | id, question_id → questions, text (≤4000), score (0–10, null until graded), feedback, grading_status (`pending`/`graded`/`failed`), answered_at, graded_at | question_id unique (one answer per question) |
| `llm_calls` | id, purpose (`parse`/`subtopics`/`generate`/`grade`), model, ok, latency_ms, prompt_tokens, completion_tokens, cost_usd, created_at | one row per HTTP attempt |

## Bot behaviour

Commands: `/start`, `/ism` (rename, students), `/id`, `/dashboard` (teacher). Plain text only, no parse mode.

1. **Registration**: `/start` → if teacher: instructions. Else if registered: greeting. Else FSM state
   `waiting_name` → name validated (2–100 chars, contains a letter, not starting with `/`) → student in "Umumiy".
   If `TEACHER_TELEGRAM_IDS` is empty, `/start` also shows the user's ID with setup instructions.
2. **Teacher command** (teacher, no FSM state, text not starting with `/`): LLM `parse` → `ParsedCommand`
   (`is_quiz_request`, `topic`, `difficulty`, `questions_per_student` clamped 1..10, `group_name`).
   Not a quiz → "not understood" with an example. Creates a `draft` session.
3. **Audience**: named group found (alphabet-insensitive match) → that group; no name and ≤1 group → everyone;
   otherwise the bot asks with inline buttons (`quiz:group:<id>:<group_id|0>`).
4. **Generation**: no students → message. Else LLM `subtopics` (count = students × N, max 100, deduplicated),
   assignment `student i → subtopics[(i·N + j) mod S]`, LLM `generate` in parallel batches of ≤5 students
   (each batch retried once if incomplete). Duplicate question texts (normalized) trigger one regeneration for
   the affected students, passing other questions as "avoid". Then a preview: topic, level, audience,
   counts, 3 samples, buttons `send` / `regen` / `cancel` (buttons are removed after a press).
5. **Send**: only one `active` session at a time. Activation creates participants for students that have
   questions, marks question 1 as sent, messages each student (blocked users → `unreachable`), and posts a live
   progress message with a `close` button to the teacher.
6. **Answer** (non-teacher text): rejected with a reason if not registered / no active session / not a participant /
   finished / waiting (current question not yet sent or already answered). Otherwise the answer is stored
   (`pending`), graded by LLM `grade` (`Grade`: score 0–10, feedback), the student gets "Baho: X/10" + feedback
   (or "saved, grade later" on failure), then the next question or the final total.
7. **Close**: teacher button, all participants done/unreachable, or auto-close timeout. Closing is atomic
   (`UPDATE … WHERE status='active'`), so it happens once. Failed gradings are retried once; unfinished students get
   their total; the teacher gets a summary (answered/participants, average, top 3, silent students, ungraded count).

All AI text shown to users passes through `to_new_alphabet` (o'/g'/sh/ch → ö/ğ/ş/ç, English terms untouched).

## LLM requests (OpenRouter chat completions)

`POST {OPENROUTER_BASE_URL}/chat/completions` with `Authorization: Bearer <key>`, body: `model`, system + user
messages, `temperature`, `max_tokens`, `reasoning: {"effort": "none"}`,
`response_format: {"type": "json_schema", "json_schema": {"name", "strict": true, "schema"}}` (schema from the
Pydantic output model, `extra="forbid"`), `provider: {"require_parameters": true}`.
Timeout 60 s; up to 3 attempts with 1 s / 2 s backoff on network errors, HTTP 408/409/425/429/5xx and invalid JSON;
other 4xx fail immediately; at most 8 concurrent calls. Untrusted text (teacher command, student answer) goes only
in the user message inside `<command>` / `<student_answer>` tags; closing tags inside the text are neutralized.

## HTTP API (no auth in phase 1; JSON)

| Method | Path | Request | Response / errors |
|---|---|---|---|
| GET | `/api/health` | — | `{status: ok|degraded, database, bot: ok|error|disabled, bot_error, build}` |
| GET | `/api/groups` | — | `[{id, name, is_default, students}]` |
| POST | `/api/groups` | `{name}` | 201 group; 409 name taken (alphabet/case-insensitive); 422 invalid name |
| PATCH | `/api/groups/{id}` | `{name}` | group; 404, 409, 422 |
| DELETE | `/api/groups/{id}` | — | 204; students move to "Umumiy"; 409 for the default group; 404 |
| PATCH | `/api/students/{id}` | `{group_id}` | `{id, group_id}`; 404 student or group |
| GET | `/api/stats/overview` | `group_id?`, `days?` (1–366) | `{kpis: {students, sessions, avg_score, answer_rate}, trend[], by_topic[], by_difficulty[], top_students[]}` |
| GET | `/api/students` | `group_id?`, `search?`, `sort=name|avg_score|answers|last_activity`, `order=asc|desc`, `page`, `size≤100` | `{items[], total, page, size}`; search uses `normalize_uz` |
| GET | `/api/students/{id}` | — | `{student, answers[≤200]}`; 404 |
| GET | `/api/sessions` | `group_id?`, `page`, `size≤100` | `{items[], total, page, size}` (only active/closed) |
| GET | `/api/sessions/{id}` | — | `{session, command, participants[{…, questions[]}]}`; 404 for drafts/cancelled |

Statistics count only `active`/`closed` sessions. `group_id` filters by the students' current group.
Error `detail` strings are Uzbek (shown in the UI).

## Security rules (phase 1)

- No dashboard authentication by the user's decision. Compensating controls: `HOST` must be `127.0.0.1` or
  `localhost` (startup fails otherwise), `TrustedHostMiddleware` (loopback hosts only, against DNS rebinding),
  POST/PUT/PATCH under `/api/` require `Content-Type: application/json` (415 otherwise, against CSRF).
  **Adding network access requires adding auth first.**
- Teacher actions are accepted only from `TEACHER_TELEGRAM_IDS`.
- Secrets only from env / `.env`; config errors list variable names, never values.

## Environment variables

Required: `TELEGRAM_BOT_TOKEN`, `OPENROUTER_API_KEY`.
Optional: `TEACHER_TELEGRAM_IDS` (comma-separated ints), `OPENROUTER_MODEL` (default `qwen/qwen3.8-27b`),
`OPENROUTER_BASE_URL`, `DATABASE_URL` (default `sqlite+aiosqlite:///data/app.db`), `HOST` (`127.0.0.1`),
`PORT` (8000), `QUIZ_AUTO_CLOSE_MINUTES` (30, 1–600), `LOG_LEVEL` (`INFO`).

## Dashboard (`app/web`)

Single page, hash routes `#overview`, `#students`, `#sessions`, `#sessions/<id>`, `#settings`; icon rail
(top-bar select below 768 px); "Çuqur moviy" dark theme from the owner's design rules. Overview: group select,
range (7 / 30 days / all), 4 KPI tiles, trend line (2×2), topic ranking bars, difficulty donut, top students.
Students: search, group chips with counts, sortable table, paging, bulk "move to group", detail drawer.
Sessions: table and detail page with per-student accordion and a properties rail. Settings: create / rename /
delete groups (typed confirmation), system status. DOM is built with `textContent` only (no `innerHTML`).

## Key decisions

- **SQLite instead of PostgreSQL, no Docker** — the owner wants a clone-and-run project on the teacher's PC.
- **No Node build for the dashboard** — only Python + uv required; Chart.js / Lucide from CDN with SRI.
- **Different questions per student** (owner's choice) — subtopic plan + batched generation + duplicate check.
- **One active session at a time** — keeps "which question is this answer for" unambiguous.
- **State in the DB, not in memory** — a bot restart continues an active session (only the name-entry FSM is in memory).
- **Reasoning disabled** for the default model — lower latency and cost during a live lesson.

## Commands

`uv run poe start | dev | test | check | lint | format | migrate | audit | smoke-ai | lint-web`.
