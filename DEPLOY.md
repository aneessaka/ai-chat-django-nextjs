# Getting the demo live in ~20 minutes

The whole point is a link the client can click. Do this before writing the proposal.

## 1. Push to GitHub

```bash
git init && git add . && git commit -m "AI chat: Django + Next.js"
gh repo create ai-chat --private --source=. --push
```

## 2. Backend on Railway

New project → Deploy from GitHub repo → set the root directory to `backend`.
Add a Postgres database from the same project; Railway injects `DATABASE_URL`.

Environment variables:

```
DJANGO_SECRET_KEY=<a long random string>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=<your-app>.up.railway.app
CORS_ALLOWED_ORIGINS=https://<your-frontend>.vercel.app
AUTH_COOKIE_SECURE=1
AUTH_COOKIE_SAMESITE=None
LLM_PROVIDER=mock
```

`SAMESITE=None` is required because the frontend and backend sit on different
sites. It only works together with `Secure=1`, which is why both are set.

Migrations run automatically on boot — see the Dockerfile `CMD`.

## 3. Frontend on Vercel

Import the repo → root directory `frontend`.

```
NEXT_PUBLIC_API_URL=https://<your-app>.up.railway.app/api
```

Deploy, then go back and correct `CORS_ALLOWED_ORIGINS` on Railway with the real
Vercel URL. This is the step everyone forgets, and the symptom is a login that
returns 200 in the network tab while the app still says you are signed out —
the browser accepted the response and dropped the cookie.

## 4. Check it end to end

1. Create an account.
2. Send a message, watch it stream.
3. **Close the tab mid-reply, reopen the conversation.** The partial answer is
   there, flagged as cut short.
4. Sign out, sign back in, history is still there.

## 5. Leave it on the mock provider

Do not put your own API key on a public demo — anyone with the link can spend
it. The mock provider streams a real markdown reply and shows every mechanism
that matters. Tell the client exactly that, and offer a live key-backed run on a
call. It reads as judgement, not as a missing feature.

## 6. Record 90 seconds

Screen record steps 1–4 above. Step 3 is the moment — no other applicant's demo
will survive it.
