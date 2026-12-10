# Upwork proposal

## The message

> I built a working version of this before writing to you — it is live here:
> **<demo link>** and the code is here: **<repo link>**.
>
> Django REST backend, Next.js App Router frontend, JWT auth, conversation
> history, and token-by-token streaming from a swappable LLM provider.
>
> Two decisions I made that are worth a minute of your time:
>
> **Streaming over SSE, not WebSockets.** Chat only needs server-to-client
> token push. SSE does that over plain HTTP with no Redis and no separate
> worker process, so the hosting bill and the number of things that can break
> both stay smaller. If you later want live presence or multi-user rooms, that
> is the point to add WebSockets — not before.
>
> **Replies are saved as they stream, not at the end.** The usual
> implementation writes the reply once the model finishes. If the user closes
> the tab mid-answer, that write never happens and the answer is gone. In the
> demo, close the tab while a reply is streaming and reopen the conversation —
> the partial answer is there, marked as cut short. That is the difference
> between a chat app and a chat demo.
>
> The auth tokens are in httpOnly cookies rather than localStorage, so an XSS
> bug in the frontend cannot walk away with a session.
>
> The demo runs on a mock provider on purpose — I would not leave a real API
> key on a public link. Happy to run it against your OpenAI or Anthropic key
> live on a call.
>
> One question before we start: **whose API key are we using, and which
> provider?** It changes cost handling and rate-limit behaviour, and it is the
> one thing I cannot decide for you.
>
> — Anees

Keep it at that. Do not add a skills list; the link is the skills list.

## Scope for this fixed price

| Included | Not included (separate milestone) |
| --- | --- |
| Django REST API + Postgres schema | Rate limiting and abuse controls |
| Registration, sign-in, sign-out, token refresh | Email verification, password reset |
| Conversation list, rename, delete | File and image uploads |
| Token streaming with stop-generation | Message editing and regeneration |
| Markdown and code rendering with copy | Team accounts and sharing |
| Bounded context window with summary fold | CI pipeline and staging environment |
| Deployment to Railway + Vercel | Custom domain and email deliverability |
| 12 backend tests, README, .env.example | Analytics and usage dashboards |

Put this table in the first reply after they respond, not in the proposal
itself. In the proposal it reads as fencing; in the follow-up it reads as
planning.

## If they ask about the price

Say it plainly: the scope in the table is what the fixed price covers, and the
right-hand column is quoted separately once they pick what they actually want.
Do not agree to "production-ready and scalable" as an open-ended phrase — ask
what load they expect and what their launch date is. A client who answers those
two questions is a client worth working with.
