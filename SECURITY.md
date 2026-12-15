# Security policy

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's **private vulnerability reporting**
(the "Security" tab of this repository → "Report a vulnerability").

Do not open public issues for security problems.

## Scope notes

- Phase 1 has no dashboard authentication by design. The server refuses to bind to anything other than
  `127.0.0.1` / `localhost`, checks the `Host` header and accepts only JSON bodies on write endpoints.
  Exposing it to a network requires adding authentication first.
- Secrets (`TELEGRAM_BOT_TOKEN`, `OPENROUTER_API_KEY`) are read only from environment variables / `.env`.
