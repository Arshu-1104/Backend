# IntelligentAssist

An offline-first FastAPI assistant prototype with PostgreSQL conversation history, JWT authentication and logout revocation, private demo orders, confirmed support tickets, prompt-injection checks, and document retrieval. It works without an AI API key or AWS account.

The default assistant uses BM25 retrieval with Porter stemming and a source-cited extractive answer. An optional OpenAI-compatible chat-completions endpoint can improve response wording; if it is unset or unavailable, the offline answer is used. No model key is included in this repository.

## Start locally with Docker

Requirements: Docker Desktop running and Docker Compose available in PowerShell.

1. Copy `.env.example` to `.env` if you do not already have a local `.env`. Set `JWT_SECRET` to a random string of at least 32 characters and set a private `POSTGRES_PASSWORD`. Never commit `.env`.
2. Start the API and PostgreSQL:

   ```powershell
   docker compose up --build -d
   ```

3. Check the API at `http://localhost:8000/health` and open interactive docs at `http://localhost:8000/docs`.
4. Stop the containers with `docker compose down`. Data stays in the local `postgres_data` volume; to intentionally remove that local data, run `docker compose down --volumes`.

PostgreSQL is not published to the host. The API is exposed at port 8000 for local development.

## Demo account and sample orders

Register `demo@example.com` with a password you choose (minimum 12 characters). At registration, sample orders `IA-1001` and `IA-1002` are assigned to that user. There is no shared or hard-coded demo password. Other accounts cannot list or retrieve these orders.

Create a conversation and send `Track order IA-1001` or `Where is IA-1001?`. For the document question `How do I return a damaged item?`, the answer cites **Orders, delivery, and returns**. See the [7-minute video script](docs/demo-script.md) for the exact PowerShell demo commands, including the isolated API-failure scenario.

## Optional model

No model is configured by default. For a local Ollama OpenAI-compatible endpoint, add these settings to your untracked `.env` and restart the API:

```dotenv
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_MODEL=llama3.2
LLM_API_KEY=
LLM_TIMEOUT_SECONDS=20
```

For another OpenAI-compatible service, set its base URL, model, and `LLM_API_KEY` in `.env`. A model response only answers knowledge questions with retrieved source excerpts; it cannot execute API actions. The API falls back to its offline answer if the endpoint is not configured or is unavailable. Do not put a real key in source code, tests, screenshots, or GitHub.

## Demo-only upstream failure

The order adapter has a deterministic failure switch for the video. It is off by default and validated so it can only be enabled when `APP_ENV=demo`. For the local demo, set `$env:APP_ENV = "demo"` and `$env:DEMO_API_FAILURE = "true"` in PowerShell, then recreate the API with `docker compose up -d --force-recreate api`. Restore the switch with `$env:DEMO_API_FAILURE = "false"` and recreate the API. Production Compose explicitly sets `APP_ENV=production`; production configuration rejects the demo failure switch.

## Run locally without Docker

Requires Python 3.12+ and PostgreSQL. Create and activate a virtual environment, then install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Set `DATABASE_URL` and a strong `JWT_SECRET` in `.env`, then start `uvicorn app.main:app --reload`.

## Tests

The tests create a separate SQLite database and do not need PostgreSQL, a model, API credentials, or AWS:

```powershell
python -m pytest -q
```

## API and design

- [API reference](docs/api.md) — routes, authorization, response behavior, and errors.
- [Architecture diagram](docs/architecture.md) — implemented local request path and proposed AWS layout.
- [Demo recording script](docs/demo-script.md) — timed seven-minute walkthrough.
- FastAPI also serves generated OpenAPI at `/openapi.json` and interactive docs at `/docs`.

## CI/CD and deployment status

GitHub Actions uses current Node 24-compatible major versions for checkout, Python setup, and AWS credentials. CI runs compile checks and pytest, then builds the Docker image, starts it with PostgreSQL, and checks `/health`. AWS deployment is skipped unless the repository Actions variable `AWS_DEPLOY_ENABLED` is exactly `true`. To enable it, set that repository variable and configure the `production` GitHub environment with `AWS_DEPLOY_ROLE_ARN` as a secret and `AWS_REGION`, `AWS_DEPLOY_BUCKET`, and `AWS_EC2_INSTANCE_ID` as variables, then provision the resources shown in the architecture proposal.

**AWS has not been deployed or provisioned.** The AWS diagram and Compose deployment file are proposals/configuration, not a live service.

## Security decisions and limitations

- Passwords use Argon2; expiring JWTs include unique IDs, and logout revokes the current token in PostgreSQL.
- Conversations, orders, and tickets are scoped to their owning account. Order lookups for missing and foreign-owned IDs return the same generic response.
- Ticket creation is allowlisted, requires confirmation, creates a unique database record, and pending confirmations are owner-scoped, single-use, and expire after 15 minutes.
- Prompt-injection checks are heuristic, not a complete defense. Retrieved text is passed to an optional model as untrusted reference data; model output is cited but cannot invoke tools.
- BM25/Porter retrieval and the fallback answer are local and deterministic. The bundled sample documents are read from the application image; no S3 document loader is implemented.
- Sample orders and ticket actions are simulated. `DEMO_API_FAILURE` only simulates an order API outage and is disabled unless the app is explicitly in demo mode.
- The rate limiter is in memory and per process. Production multi-instance deployments need a shared limiter and trusted-proxy configuration.
- Prototype startup uses SQLAlchemy `create_all`; reviewed migrations, token-revocation cleanup/retention, and production-grade operational monitoring are not included.
