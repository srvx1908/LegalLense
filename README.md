# LegalLens

LegalLens is an AI-powered court-document explainer. The current prototype runs entirely in the browser with local storage.

## Stack

- Frontend: React + Vite
- Current prototype: React + Vite + browser local storage
- Planned service stack: Python/FastAPI, PostgreSQL, ChromaDB, PyMuPDF, Transformers, and LangChain

## Run locally

1. Run `npm install` in `frontend/`.
2. Run `npm run dev` in `frontend/`.
3. Visit `http://localhost:5173`.

## Implemented service boundaries

The active UI implements sign-up, login, logout, protected document history, and local document metadata storage. The development API uses local SQLite by default; set `DATABASE_URL` to PostgreSQL later for deployment.
# LegalLense
