# API reference

The interactive, generated OpenAPI reference is available at `/docs`; the JSON schema is at `/openapi.json`. All request and response bodies are JSON. Authenticated routes require `Authorization: Bearer <access_token>`.

| Method | Path | Authentication | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Check API and database availability |
| `POST` | `/api/auth/register` | No | Register and receive a JWT |
| `POST` | `/api/auth/login` | No | Authenticate and receive a JWT |
| `GET` | `/api/auth/me` | Yes | Return the authenticated account |
| `POST` | `/api/conversations` | Yes | Create a private conversation (`{"title":"Demo"}`) |
| `GET` | `/api/conversations` | Yes | List the authenticated user's conversations |
| `GET` | `/api/conversations/{id}/messages` | Yes | Read messages in an owned conversation |
| `POST` | `/api/conversations/{id}/messages` | Yes | Send a message and receive assistant reply, intent, RAG sources, and optional action |
| `POST` | `/api/actions/{id}/confirm` | Yes | Confirm or cancel an owned pending action (`{"confirm":true}`) |

Registration/login accept `{"email":"name@example.com","password":"at-least-12-characters"}`. A successful response includes `access_token`, `token_type`, `expires_in`, and the user. Message input is `{"content":"..."}`; content must be 1–4000 characters. A sensitive ticket action returns `action.status="confirmation_required"` with an `action_id`; confirming it consumes the action. A successful order lookup returns the simulated order in `action.result`.

Common errors: `401` missing/invalid authentication; `404` unknown or non-owned conversation/action; `409` duplicate email or already-consumed action; `410` expired confirmation; `422` invalid request; `429` rate limit; `503` simulated upstream integration outage. The API never returns another user's conversation or pending action.
