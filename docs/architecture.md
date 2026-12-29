# IntelligentAssist architecture

## Implemented prototype

```mermaid
flowchart LR
    Client[Client] -->|JWT| API[FastAPI]
    API --> Auth[Argon2 login<br/>JWT issue, revoke, verify]
    API --> Guard[Validation<br/>rate limit, injection checks]
    Guard --> Intent[Deterministic intent routing]
    Intent --> Orders[Owner-scoped order lookup]
    Intent --> Tickets[Pending action<br/>explicit confirmation]
    Intent --> RAG[BM25 + Porter stemming]
    RAG --> Docs[Bundled Markdown documents]
    RAG --> Answer[Optional OpenAI-compatible model<br/>offline cited fallback]
    API --> DB[(PostgreSQL<br/>users, conversations, messages,<br/>orders, tickets, revoked tokens)]
    Orders --> DB
    Tickets --> DB
```

Orders `IA-1001` and `IA-1002` are seeded for the user registered with `DEMO_ACCOUNT_EMAIL` (default `demo@example.com`). Order lookup filters by both order ID and authenticated user. Ticket confirmation persists a unique ticket ID, owner, conversation, summary, and status. Logout stores the JWT ID in the revoked-token table.

The optional model uses a configured OpenAI-compatible chat-completions URL. Retrieved excerpts are labeled as untrusted reference data in the system instruction; model text cannot call actions. Without a configured or reachable model, the deterministic answer is built from the top BM25 excerpt and includes its source title.

`DEMO_API_FAILURE` simulates an order API outage only when `APP_ENV=demo`; it defaults to off and production settings reject it. The implementation does not call a real order or ticket service.

## Proposed AWS deployment (not deployed)

```mermaid
flowchart TB
    User[Users] --> ALB[HTTPS Application Load Balancer]
    ALB --> EC2[Private EC2<br/>Dockerized FastAPI]
    EC2 --> RDS[(Private RDS PostgreSQL)]
    EC2 --> S3[(Private S3<br/>future document source)]
    EC2 --> CW[CloudWatch logs and alarms]
    Secrets[AWS Secrets Manager] --> EC2
    Deploy[GitHub Actions OIDC] --> Role[IAM deployment role<br/>scoped S3 and SSM]
```

This is a proposal, not provisioned AWS infrastructure. The current app reads sample Markdown documents from its image; an S3 document loader is not implemented. The workflow skips deployment unless the repository Actions variable `AWS_DEPLOY_ENABLED` equals `true`.

For a real deployment, use TLS at the load balancer, private subnets and restrictive security groups, encrypted RDS/S3, S3 public-access blocks, a least-privilege EC2 instance role, GitHub OIDC, and Secrets Manager. Configure CloudWatch log retention and alarms. Replace `create_all` with reviewed migrations and the per-process in-memory rate limiter with a shared store before scaling.
