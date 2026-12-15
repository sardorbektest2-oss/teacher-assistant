# Third-party code

No third-party code is copied into this repository. Python dependencies are listed in `pyproject.toml`
and pinned in `uv.lock`. The dashboard loads these libraries at runtime from a CDN (pinned version + SRI hash):

| Library | License |
|---|---|
| Chart.js 4 | MIT |
| Lucide icons | ISC |
