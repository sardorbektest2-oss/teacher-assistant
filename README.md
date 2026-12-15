# Teacher Assistant

Prompt Engineering ustozi uçun Telegram AI yordamçi. Dars vaqtida ustoz botga oddiy matn bilan buyruq yozadi:

> Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering

Bot buyruqni tuşunadi, **har öquvçiga alohida** savollar tuzadi, ustozga körsatadi va ruxsat bilan yuboradi.
Öquvçi javob yozadi — AI 0–10 ball va qisqa izoh qöyadi. Natijalar kompyuterdagi dashboard'da körinadi.

AI: [OpenRouter](https://openrouter.ai), default model `qwen/qwen3.8-27b`.

## 1-bosqiç imkoniyatlari

- Öquvçi botga `/start` yozadi va ismini kiritadi (ismni özgartiriş: `/ism`).
- Ustoz tabiiy tilda buyruq beradi: mavzu, daraja (oson / örta / qiyin), har kimga neçta savol, guruh.
- Yuborişdan oldin preview: **Yuboriş**, **Qayta yaratiş**, **Bekor qiliş**.
- Har javobdan keyin öquvçi bahoni va izohni darhol köradi.
- Ustozda jonli holat ("12/30 öquvçi tugatdi") va **Yakunlaş** tugmasi; sessiya 30 daqiqadan keyin özi yopiladi.
- Yakunda ustozga xulosa: örtaça ball, eng yaxşi natijalar, javob bermaganlar.
- Dashboard: umumiy statistika, öquvçilar, sessiyalar, guruhlar.

## Talablar

- Internet (Telegram va OpenRouter uçun).
- [uv](https://docs.astral.sh/uv/) — Python paketlarini boşqaradi; kompyuterda Python 3.12 bölmasa, özi örnatadi.
- Git (loyihani yuklab oliş uçun).
- Telegram bot tokeni va OpenRouter API kaliti (pastda).

Docker, PostgreSQL va Node.js **kerak emas**: ma'lumotlar `data/app.db` (SQLite) faylida saqlanadi.

## Örnatiş

1. uv örnating (bir marta):

   Windows (PowerShell):
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
   macOS / Linux:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Loyihani yuklab oling va paketlarni örnating:
   ```bash
   git clone <repo-manzili> teacher-assistant
   cd teacher-assistant
   uv sync
   ```

3. Sozlamalar faylini yarating: `.env.example` ni `.env` nomi bilan nusxalang
   (Windows: `copy .env.example .env`, macOS / Linux: `cp .env.example .env`) va töldiring:

   | Özgaruvçi | Qayerdan olinadi |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | Telegram'da [@BotFather](https://t.me/BotFather) → `/newbot` |
   | `OPENROUTER_API_KEY` | [openrouter.ai/keys](https://openrouter.ai/keys) (hisobda ozgina balans bölişi kerak) |
   | `TEACHER_TELEGRAM_IDS` | Öz Telegram ID'ingiz — 5-qadamda bot özi körsatadi |

   Ixtiyoriy: `OPENROUTER_MODEL` (boşqa model), `PORT` (default 8000), `QUIZ_AUTO_CLOSE_MINUTES` (default 30).

4. Işga tuşiring:
   ```bash
   uv run poe start
   ```
   Bitta buyruq bazani tayyorlaydi, botni va dashboard'ni yoqadi. Dashboard: <http://127.0.0.1:8000>

5. Telegram'da botingizga `/start` yozing. `TEACHER_TELEGRAM_IDS` böş bölsa, bot ID'ingizni körsatadi —
   uni `.env` ga yozing, terminalda `Ctrl+C` bosib, `uv run poe start` ni qayta işga tuşiring.

## Foydalaniş

**Ustoz** botga oddiy matn yozadi:

- `Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering`
- `PE-1 guruhiga few-shot prompting haqida 2 tadan qiyin savol ber`
- `/dashboard` — dashboard havolasi

**Öquvçilar** botni oçib `/start` bosadi va ismini yozadi. Savol kelganda har biriga bitta xabar bilan javob yozadi.

**Guruhlar:** hamma avval "Umumiy" guruhga tuşadi. Dashboard → **Sozlamalar** da guruh yarating,
**Öquvçilar** bölimida öquvçilarni belgilab, guruhga ötkazing. Guruhlar bittadan köp bölsa, bot savol yuborişdan
oldin "kimga?" deb söraydi.

Bot va dashboard kompyuteringiz yoqiq va `uv run poe start` işlab turgan paytda işlaydi.

## AI sifatini tekşiriş

Darsdan oldin model özbekça töğri yozayotganini tekşiriş (haqiqiy OpenRouter çaqiruvi, taxminan $0.001):

```bash
uv run poe smoke-ai
```

Natija yoqmasa, `.env` da `OPENROUTER_MODEL` ni boşqa modelga almaştiring.

## Testlar va tekşiruv

```bash
uv run poe test
```
```bash
uv run poe check
```
`check` — ruff (lint va format), mypy, modul çegaralari (import-linter), ölik kod (vulture) va testlar.
Qamrov hisoboti:
```bash
uv run pytest --cov=app --cov-report=term-missing
```
Dashboard JS/CSS lint'i (ixtiyoriy, Node.js kerak): `uv run poe lint-web`.

## Loyiha tuzilmasi

| Yöl | Vazifasi |
|---|---|
| `app/main.py` | FastAPI ilovasi; bot polling va avtomatik yopiş fon vazifalarini yoqadi |
| `app/__main__.py` | `uv run poe start`: sozlamalarni tekşiradi, migratsiya qiladi, serverni yoqadi |
| `app/core/` | Sozlamalar, DB, log, health, özbek alifbosi yordamçilari, lokal himoya |
| `app/llm/` | OpenRouter klienti (retry, structured output) va `llm_calls` jurnali |
| `app/students/` | Öquvçilar va guruhlar: röyxatdan ötiş, sozlamalar API |
| `app/quizzes/` | Buyruq tahlili, savol generatsiyasi, yuboriş, baholaş, yakunlaş |
| `app/stats/` | Dashboard uçun statistika API |
| `app/bot/` | Telegram dispatcher yiğiş |
| `app/web/` | Dashboard sahifasi (HTML, CSS, JS) |
| `migrations/` | Alembic migratsiyalari |
| `tests/` | Testlar (OpenRouter va Telegram soxtalari bilan) |
| `scripts/smoke_ai.py` | Haqiqiy AI sinovi |

## Xavfsizlik

- 1-bosqiçda dashboard'da parol yöq. Şuning uçun server faqat `127.0.0.1` da oçiladi — uni faqat şu kompyuterdan
  köriş mumkin. `HOST` ni boşqa manzilga özgartirsangiz, ilova işga tuşmaydi.
- `.env` faylini heç kimga yubormang va GitHub'ga yuklamang (u `.gitignore` da).

## Muammolar

| Belgi | Sabab va yeçim |
|---|---|
| Ilova "Invalid configuration" deb töxtadi | `.env` da körsatilgan özgaruvçi yöq yoki böş |
| Dashboard'da "Telegram bot işlamayapti" | Token notöğri — @BotFather'dan qayta nusxalang |
| Bot "AI hozir javob bermadi" deydi | OpenRouter kaliti yoki balansini tekşiring: `uv run poe smoke-ai` |
| "address already in use" | 8000-port band: `.env` ga `PORT=8010` yozing |

## Litsenziya

[MIT](LICENSE) — kodni bemalol işlatiş, özgartiriş va tarqatiş mumkin; mualliflik yozuvi saqlanişi kerak.
Uçinçi tomon kutubxonalari öz litsenziyalarida: [ASSETS.md](ASSETS.md), [THIRD_PARTY.md](THIRD_PARTY.md).




===============
Prompts

Men Promt Engineer ustozman, menga AI assistan kerak. AI assiatant  dars vaqtida öquvçilarga men aytgan mavzu yuzasidan savol berib, javoblarini baholaşi kerak. Öquvşilarni statistikasini  dashboardda köra olay. Telegram bot işlating. Openrouter API işlating. Default ai qwen 3.8 27B. Misol; 'Öquvçilarga Prompt Engineeringdan 3 tadan oson savol bering' desam qila olişi kerak.  Bu birinçi bosqiç keyingi qismlarni nimalar yaxşilanişini keyingi bosqiçda aytaman.