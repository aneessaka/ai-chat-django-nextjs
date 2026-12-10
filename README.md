# AI Chat — Django + Next.js

A production-shaped chat application: Django REST backend, Next.js App Router
frontend, token-by-token streaming from a pluggable LLM provider, cookie-based
JWT auth, and persisted conversation history.

It runs end to end with **no API key** — the default provider is a deterministic
mock, so the app, the demo and the test suite all work before any billing is set up.

---

## Run it

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser        # optional, for /admin
python -m uvicorn config.asgi:application --port 8000
```

Use an **ASGI server** (uvicorn/daphne), not `runserver`. The streaming endpoint
is an async view; under WSGI the reply is buffered and arrives in one lump.

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Open http://localhost:3000.

### Point it at a real model

In `backend/.env`:

```
LLM_PROVIDER=anthropic          # or openai
ANTHROPIC_API_KEY=sk-ant-...
LLM_MODEL=claude-sonnet-4-6     # optional; each provider has a sane default
```

Nothing else changes. The view never learns which provider is in use.

---

## Architecture decisions

**SSE, not WebSockets.** Chat needs one thing: server-to-client token push. SSE
gets that over plain HTTP with no Redis, no Channels, no separate worker
process. WebSockets would double the infrastructure for a duplex channel the
product never uses. If live multi-user presence is added later, that is the
point to revisit it — not before.

**JWT in httpOnly cookies, not localStorage.** A token in localStorage is
readable by any script on the page, so one XSS bug is a stolen session. The
cookie is set by the server, never touched by JavaScript, and the frontend
sends it with `credentials: "include"`. Cost: CORS must name exact origins and
`CORS_ALLOW_CREDENTIALS` must be on — wildcards will not work.

**Replies are persisted as they stream, not at the end.** The obvious
implementation saves the assistant message in the generator's `finally` block.
It does not survive a client disconnect: closing an async generator raises
`GeneratorExit`, and awaiting after that point is not allowed, so the database
write is skipped exactly when the user has already seen half an answer. Instead
the assistant row is created empty before the first token and flushed
periodically. A dropped connection leaves a real row marked `truncated=True`,
and the UI says so.

**The context window is bounded.** Replaying an entire conversation on every
turn makes a chat app slower and more expensive the longer it runs. The last
`CONTEXT_MESSAGE_LIMIT` turns go through verbatim; anything older is
represented by the conversation's stored summary.

**SQLite by default, Postgres by `DATABASE_URL`.** Zero setup to run, one
environment variable to deploy.

---

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/auth/register/` | Create an account, set auth cookies |
| POST | `/api/auth/login/` | Sign in, set auth cookies |
| POST | `/api/auth/refresh/` | Rotate the access token |
| POST | `/api/auth/logout/` | Clear auth cookies |
| GET | `/api/auth/me/` | Current user |
| GET/POST | `/api/conversations/` | List / create |
| GET/PATCH/DELETE | `/api/conversations/{id}/` | Detail with messages / rename / delete |
| GET | `/api/conversations/{id}/messages/` | Messages only |
| POST | `/api/conversations/{id}/stream/` | Send a message, receive an SSE reply |

Stream events: `start`, `token`, `done`, `error`. Every conversation endpoint is
scoped to the signed-in user — another user's id returns 404, not 403, so the
API does not confirm that the row exists.

---

## Tests

```bash
cd backend && python manage.py test
```

12 tests covering cookie flags, auth rejection, per-user isolation, token
emission, title generation, partial-reply persistence on disconnect, and the
context-window fold.

```bash
cd frontend && npm run typecheck && npm run build
```

---

## Deploying

- Backend: Railway / Render / Fly, ASGI start command
  `uvicorn config.asgi:application --host 0.0.0.0 --port $PORT`.
- Frontend: Vercel. Set `NEXT_PUBLIC_API_URL` to the backend's `/api` URL.
- Set `AUTH_COOKIE_SECURE=1` behind HTTPS.
- If the two live on different sites, set `AUTH_COOKIE_SAMESITE=None` (and keep
  `Secure=1`, or browsers drop the cookie).
- Behind nginx, `proxy_buffering off` for the stream path. The view already
  sends `X-Accel-Buffering: no`, which is enough for most setups.

---

## Not included

Rate limiting, email verification and password reset, file uploads, message
editing and regeneration, markdown/code rendering, and a CI pipeline. Each is a
clean addition on top of what is here.

---

## Deploying and pitching

See `DEPLOY.md` for a 20-minute path to a live demo, and `PROPOSAL.md` for the
scope split.
