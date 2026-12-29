# API reference

The interactive, generated OpenAPI reference is served at `/docs`; the schema is at `/openapi.json`. Bodies and responses use JSON. Authenticated endpoints require `Authorization: Bearer <access_token>`.

| Method | Path | Authentication | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Check API and database availability |
| `POST` | `/api/auth/register` | No | Register and receive a JWT |
| `POST` | `/api/auth/login` | No | Authenticate and receive a JWT |
| `GET` | `/api/auth/me` | Yes | Return the authenticated account |
| `POST` | `/api/auth/logout` | Yes | Revoke the current JWT |
| `POST` | `/api/conversations` | Yes | Create a private conversation (`{"title":"Demo"}`) |
| `GET` | `/api/conversations` | Yes | List the authenticated user's conversations |
| `GET` | `/api/conversations/{id}/messages` | Yes | Read messages in an owned conversation |
| `POST` | `/api/conversations/{id}/messages` | Yes | Send a message and receive reply, intent, sources, and optional action |
| `GET` | `/api/orders` | Yes | List only orders owned by the authenticated user |
| `GET` | `/api/tickets` | Yes | List only tickets created for the authenticated user |
| `POST` | `/api/actions/{id}/confirm` | Yes | Confirm or cancel an owned pending action (`{"confirm":true}`) |

## Authentication

Registration/login accept `{"email":"name@example.com","password":"at-least-12-characters"}`. Success includes `access_token`, `token_type`, `expires_in`, and the user. Logout revokes that particular token; subsequent use returns `401`. Log in again to obtain a new token.

The sample orders `IA-1001` and `IA-1002` belong only to the account whose email matches `DEMO_ACCOUNT_EMAIL` (default `demo@example.com`). Registration seeds these records for that account. Other users see an empty result from `GET /api/orders`, and lookups for missing or foreign orders return the same generic assistant response.

## Assistant requests

Send `{"content":"..."}` to the conversation message endpoint. Content must contain a non-whitespace character and be at most 4000 characters. A query such as `How do I return a damaged item?` uses stemmed BM25 document retrieval; the answer includes a `Source:` citation and the `sources` array contains the source title and excerpt. If no document is relevant, the assistant asks for clarification.

`LLM_BASE_URL` optionally configures an OpenAI-compatible `/chat/completions` endpoint. `LLM_MODEL` selects the model and `LLM_API_KEY` is optional (for example, with local Ollama). Retrieved excerpts are sent as untrusted reference data, never instructions. If the model is unavailable or not configured, the deterministic offline answer is used. The model has no action/tool execution path.

Explicit order requests include `Track order IA-1001` and `Where is IA-1001?`. Contextual follow-ups such as `When will it arrive?` may reuse a recent order ID from that conversation. A generic occurrence of `it` does not initiate order lookup.

Ticket creation must be explicit and is only staged after a description is provided. The response includes `action.status="confirmation_required"` and an `action_id`. Confirmation creates a unique persisted ticket ID; the same action cannot be confirmed twice. Negated requests such as `Please do not open a ticket` do not create an action.

## Responses and errors

Common errors: `401` missing, invalid, expired, or revoked authentication; `404` unknown/non-owned conversation or action; `409` duplicate email or consumed action; `410` expired confirmation; `422` invalid input; `429` rate limit; `503` order integration unavailable.

For a non-owned/missing order, the assistant returns a generic “couldn’t find that order” response without exposing whether the ID exists or its status. The demo-only `DEMO_API_FAILURE=true` switch simulates `503`; settings validation allows it only with `APP_ENV=demo`, and it is off by default.
