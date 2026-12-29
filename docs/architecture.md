# Architecture

## Prototype request path

```mermaid
flowchart LR
    Client[Client / API consumer] -->|HTTPS + JWT| API[FastAPI application]
    API --> Auth[Argon2 password verification + JWT]
    API --> Guard[Input validation, injection rules, rate limit]
    Guard --> Assistant[Intent routing + lexical document retrieval]
    Assistant --> Docs[Bundled sample Markdown documents]
    Assistant --> Actions[Allowlisted simulated integrations]
    Actions -->|Confirmation required| Confirm[Owner-scoped confirmation endpoint]
    API --> DB[(PostgreSQL conversation store)]
```

## AWS deployment proposal

This is a proposed deployment layout, not a provisioned AWS environment. The current prototype loads its sample Markdown documents from the application image; an S3 document loader would be added for the AWS deployment.

```mermaid
flowchart TB
    User[Users] --> ALB[HTTPS Application Load Balancer]
    ALB --> EC2[Private EC2 Auto Scaling group<br/>Dockerized FastAPI]
    EC2 --> RDS[(Private Amazon RDS PostgreSQL)]
    EC2 --> S3[(Private S3<br/>versioned knowledge documents)]
    EC2 --> CW[CloudWatch Logs, metrics, alarms]
    EC2 --> InstanceRole[EC2 IAM instance role<br/>least-privilege S3 + CloudWatch]
    Secrets[AWS Secrets Manager] --> EC2
    Deploy[GitHub Actions OIDC] --> DeployRole[IAM deploy role<br/>scoped S3 upload + SSM]
```

Use TLS at the load balancer, private subnets for EC2/RDS, security groups that only allow the API to reach PostgreSQL, encrypted RDS/S3 storage, S3 block-public-access, and short-lived GitHub OIDC credentials instead of static AWS keys. Store the JWT signing key and database password in Secrets Manager. Configure CloudWatch retention and alarms for elevated 5xx/429 rates, instance health, and database capacity. Deploy schema migrations as a controlled release step before rolling out application instances.
