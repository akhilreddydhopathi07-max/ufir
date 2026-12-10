# u-FIR UI v3 (web/)

A single-page app (React, Vite, TypeScript) served by FastAPI under `/app`. v1 and v2 (Streamlit) are unchanged.

- Every read goes through the API in `src/api/main.py` with the signed-in demo user's `X-Role`, `X-Jurisdiction` and `X-User` headers.
- `dist/` is committed, so the presenting laptop needs no Node. Rebuild after a change: `npm ci` then `npm run build`.
- Strings: `src/strings/base.json` is generated from `src/ui/i18n.py` by `python tools/export_i18n.py`; `src/strings/v3.json` holds only strings new in v3.
- Offline: no CDN, no external font, no map tile. System fonts only.
