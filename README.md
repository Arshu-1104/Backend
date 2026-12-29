# IntelligentAssist

A runnable, security-focused assistant prototype built with FastAPI and PostgreSQL. It includes JWT authentication, private persisted conversations, retrieval from bundled sample documents, allowlisted simulated actions, confirmation for support-ticket creation, request validation, prompt-injection checks, rate limiting, structured application logs, and a health endpoint.

The prototype intentionally uses deterministic intent routing and lexical document ranking instead of a hosted LLM or vector database. It needs no paid service or API key. Its integrations are local simulations; replace them with real services only after adding authorization, timeouts, audit controls, and secret management.

## Run with Docker Compose

1. Copy `.env.example` to `.env` and replace `JWT_SECRET` with a random value of at least 32 characters. For example, use `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Start PostgreSQL and the API with `docker compose up --build`.
3. Open interactive API documentation at `http://localhost:8000/docs`; check `http://localhost:8000/health`.

`compose.yaml` publishes only the API port. PostgreSQL persists data in a Docker volume. The example PostgreSQL password is for local development only; set `POSTGRES_PASSWORD` in `.env`. For an external database, set `DATABASE_URL` to its connection string.

## Run locally

Requires Python 3.12+ and PostgreSQL. Create a virtual environment, install development dependencies, configure `.env` with a reachable PostgreSQL URL and strong `JWT_SECRET`, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

For tests, pytest configures an isolated SQLite database automatically:

```powershell
pytest -q
```

## API quick start

All endpoints except `GET /health`, registration, login, and OpenAPI documentation require `Authorization: Bearer <access_token>`.

```powershell
$register = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/register `
  -ContentType application/json `
  -Body '{"email":"demo@example.com","password":"a-secure-password"}'
$headers = @{ Authorization = "Bearer $($register.access_token)" }
$conversation = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/conversations `
  -Headers $headers -ContentType application/json -Body '{"title":"Demo"}'
$conversationId = $conversation.id
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8000/api/conversations/$conversationId/messages" `
  -Headers $headers -ContentType application/json `
  -Body '{"content":"What are your support hours?"}'
```

See the [API reference](docs/api.md), OpenAPI UI for request and response schemas, and [the demonstration script](docs/demo-script.md) for the walkthrough.

## CI/CD

GitHub Actions runs compile and pytest checks on pull requests and pushes. The AWS deploy job is skipped unless the `production` GitHub environment variable `AWS_DEPLOY_ENABLED` is set to `true`, so CI succeeds without AWS infrastructure. To enable deployment, provision the AWS resources in [the architecture proposal](docs/architecture.md) and configure that environment with `AWS_DEPLOY_ROLE_ARN` as a secret and `AWS_REGION`, `AWS_DEPLOY_BUCKET`, and `AWS_EC2_INSTANCE_ID` as variables. The assumed role needs narrowly scoped S3 upload and Systems Manager send/read permissions; the EC2 instance role needs S3 download and Systems Manager permissions. Configure `/opt/intelligentassist/.env` on EC2 with `DATABASE_URL` pointing at private RDS (use `sslmode=require`) and a strong `JWT_SECRET` before the first deploy; the workflow uses `compose.aws.yaml` and never includes this environment file in the release bundle.

## Security controls and limitations

- Passwords use Argon2 hashing; signed JWTs expire and are checked on every protected request.
- Conversation lookup and pending-action confirmation enforce user ownership; unknown and foreign resources return 404.
- User-provided text is length-limited. A small rule-based detector blocks common prompt override and secret-exfiltration requests. This is a prototype filter, not a guarantee against prompt injection.
- Only the explicit order lookup and ticket-creation routes are available. Ticket creation is staged, owner-scoped, single-use, and expires after 15 minutes; explicit confirmation is required.
- A per-process in-memory IP rate limiter is suitable only for a single instance. Use a shared store and trusted-proxy configuration for multi-instance production. JWTs remain valid until expiry; immediate revocation and conversation-retention policies are not implemented.
- Sample order and ticket integrations are simulated. Integration outages return HTTP 503; no external API keys are bundled.
- `AUTO_CREATE_TABLES=true` is for the prototype. Use reviewed schema migrations and managed secret storage in deployment.

## Technical decisions

FastAPI supplies typed request validation and generated OpenAPI docs. PostgreSQL stores accounts and conversation history; SQLAlchemy keeps the persistence layer explicit. The sample RAG path uses a small lexical ranker to keep the prototype offline and reproducible. API actions are separately routed and do not let model output execute arbitrary tools. Docker Compose provides a one-command local PostgreSQL setup; CI runs compile and focused API/security tests. See [the architecture and AWS deployment proposal](docs/architecture.md).
