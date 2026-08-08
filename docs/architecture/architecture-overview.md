# KnowledgeHub — Architecture Overview

**Document Version:** 0.1\
**Related Documents:**

- Product Requirements v0.1
- Functional Requirements v0.1
- Non-Functional Requirements v0.1
- Use Cases v0.1

---

# 1. Architecture Goals

The KnowledgeHub architecture shall prioritize:

1. Security
2. Tenant isolation
3. Maintainability
4. Clear separation of responsibilities
5. Reliability
6. Observability
7. Reasonable scalability
8. Developer experience
9. Testability
10. Future extensibility

The initial architecture shall avoid unnecessary distributed-system complexity.

---

# 2. Architectural Style

KnowledgeHub will initially use a:

> **Modular Monolith + Asynchronous Workers**

architecture.

The system will not start as a microservices architecture.

The application will have clear internal module boundaries while remaining deployable as a small number of independently managed runtime components.

The initial logical architecture is:

```text
                         ┌─────────────────────┐
                         │      Web Client     │
                         │  Next.js + TypeScript│
                         └──────────┬──────────┘
                                    │
                              HTTPS / API
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │      FastAPI        │
                         │    API Backend      │
                         └──────────┬──────────┘
                                    │
                 ┌──────────────────┼──────────────────┐
                 │                  │                  │
                 ▼                  ▼                  ▼
          ┌────────────┐     ┌────────────┐     ┌────────────┐
          │ PostgreSQL │     │   Redis    │     │  Qdrant   │
          │  Metadata  │     │ Queue/Cache│     │  Vectors  │
          └────────────┘     └─────┬──────┘     └────────────┘
                                   │
                                   ▼
                           ┌────────────────┐
                           │ Background     │
                           │ Worker         │
                           └───────┬────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
                    ▼              ▼              ▼
             Object Storage   Embedding       LLM Provider
                              Provider
```

---

# 3. Frontend

## Technology

The frontend will initially use:

- Next.js
- TypeScript
- Tailwind CSS
- shadcn/ui

The frontend is responsible for:

- Authentication UI
- Dashboard
- Organization management
- Knowledge base management
- Document management
- Chat interface
- Conversation history
- Settings
- Error and loading states

The frontend shall not be considered a security boundary.

All authorization decisions must be enforced by the backend.

---

# 4. Backend API

## Technology

The backend will use:

- Python
- FastAPI
- Pydantic

The API layer is responsible for:

- Request validation
- Authentication
- Authorization
- HTTP concerns
- API response formatting
- Calling application services
- Request-level observability

The API layer should not contain large amounts of business logic.

---

# 5. Application Layer

The application layer contains the primary business workflows.

Examples include:

```text
AuthenticationService
OrganizationService
MembershipService
KnowledgeBaseService
DocumentService
ConversationService
RAGService
```

Application services coordinate operations between domain logic and infrastructure.

For example:

```text
Upload Document
      │
      ▼
DocumentService
      │
      ├── Authorization
      ├── Document Repository
      ├── Object Storage
      └── Job Queue
```

The application layer should not depend directly on HTTP-specific objects where avoidable.

---

# 6. Domain Layer

The domain layer represents business concepts and rules.

Important domain concepts include:

```text
User
Organization
Membership
KnowledgeBase
Document
DocumentChunk
Conversation
Message
Citation
```

The domain layer should contain business rules that are independent from infrastructure.

---

# 7. Data Access Layer

The application will use a dedicated data access layer for persistence.

The initial relational database is:

> PostgreSQL

The data access layer should prevent business logic from becoming tightly coupled to raw database queries.

Possible repositories include:

```text
UserRepository
OrganizationRepository
MembershipRepository
KnowledgeBaseRepository
DocumentRepository
ConversationRepository
MessageRepository
```

---

# 8. PostgreSQL

PostgreSQL will be the primary system of record.

It will store relational and transactional data such as:

- Users
- Organizations
- Memberships
- Knowledge bases
- Documents
- Conversations
- Messages
- Citation metadata
- Processing state
- Audit information

PostgreSQL is responsible for authoritative application metadata.

It is not the primary vector search engine.

---

# 9. Object Storage

Original uploaded documents shall be stored in object storage rather than PostgreSQL.

Examples of compatible storage include:

- Amazon S3
- Cloudflare R2
- MinIO for local development

The application database will store metadata and references to the stored objects.

Example:

```text
PostgreSQL

Document
├── id
├── organization_id
├── knowledge_base_id
├── filename
├── status
└── storage_key
```

The PDF itself is stored in object storage.

---

# 10. Qdrant

Qdrant will be used as the vector database.

It will store:

- Document chunk embeddings
- Chunk identifiers
- Retrieval metadata required for filtering

Qdrant will not be the authoritative source for document metadata.

The relational database remains the source of truth.

---

# 11. Redis

Redis will initially support infrastructure concerns such as:

- Background job queue
- Short-lived caching where justified
- Rate limiting where appropriate
- Temporary coordination state

Redis should not become the primary source of persistent business data.

---

# 12. Background Processing

Document ingestion will be asynchronous.

The API should not perform the complete ingestion pipeline synchronously.

The initial architecture will use a background worker.

The workflow is:

```text
Upload
   │
   ▼
API
   │
   ├── Store file
   ├── Create document record
   └── Enqueue job
             │
             ▼
           Redis
             │
             ▼
          Worker
             │
             ├── Extract
             ├── Clean
             ├── Chunk
             ├── Embed
             └── Index
```

---

# 13. Document Ingestion Architecture

The ingestion pipeline will be modular.

```text
Document
   │
   ▼
Loader
   │
   ▼
Text Extraction
   │
   ▼
Text Cleaning
   │
   ▼
Chunking
   │
   ▼
Embedding
   │
   ▼
Vector Indexing
```

Each stage should have a clear responsibility.

This allows future replacement of individual components without redesigning the entire system.

---

# 14. RAG Architecture

The initial RAG pipeline is:

```text
User Question
      │
      ▼
Authentication
      │
      ▼
Authorization
      │
      ▼
Query Processing
      │
      ▼
Query Embedding
      │
      ▼
Qdrant Retrieval
      │
      ▼
Candidate Chunks
      │
      ▼
Reranking
      │
      ▼
Context Construction
      │
      ▼
LLM
      │
      ▼
Answer
      │
      ▼
Citation Mapping
      │
      ▼
API Response
```

---

# 15. Tenant Isolation

Tenant isolation is a cross-cutting architectural concern.

Every organization-owned resource shall have an explicit relationship with its organization.

Conceptually:

```text
Organization
    │
    ├── Members
    ├── Knowledge Bases
    │       └── Documents
    │               └── Chunks
    │
    └── Conversations
            └── Messages
```

The organization context shall be established from the authenticated user's membership.

It shall not be trusted from arbitrary client input.

---

# 16. Vector Tenant Isolation

Vector retrieval must apply authorization-aware filtering.

A vector search must not simply execute:

```text
search(query_vector)
```

It should execute conceptually as:

```text
search(
    query_vector,
    organization_id=current_organization,
    knowledge_base_id=current_knowledge_base
)
```

This ensures that retrieval operates within the authorized scope.

---

# 17. Authentication Architecture

The authentication system will initially use token-based authentication.

The logical flow is:

```text
Login
  │
  ▼
Credential Verification
  │
  ▼
Access Token
  │
  ▼
Authenticated Request
  │
  ▼
Identity Resolution
  │
  ▼
Organization Membership
  │
  ▼
Authorization
```

Authentication and authorization are separate concerns.

---

# 18. Authorization Architecture

Authorization shall occur at the application boundary before protected operations are executed.

Conceptually:

```text
Request
   │
   ▼
Authentication
   │
   ▼
User Identity
   │
   ▼
Organization Membership
   │
   ▼
Role / Permission Check
   │
   ▼
Resource Ownership / Scope
   │
   ▼
Business Operation
```

Authorization shall not be implemented only through frontend UI controls.

---

# 19. Soft Delete

Knowledge bases shall support soft deletion.

Conceptually:

```text
KnowledgeBase
├── id
├── name
├── created_at
├── updated_at
└── deleted_at
```

An active resource has:

```text
deleted_at = NULL
```

A deleted resource has:

```text
deleted_at != NULL
```

Normal queries should exclude soft-deleted resources.

Recovery and permanent deletion policies will be defined later.

---

# 20. Observability Architecture

Observability will be treated as a cross-cutting concern.

The system should eventually support:

```text
Application
    │
    ├── Structured Logs
    ├── Metrics
    └── Traces
```

Important operations should expose useful telemetry.

Example:

```text
Request ID
    │
    ├── API request
    ├── RAG operation
    ├── Retrieval
    ├── LLM call
    └── Background job
```

---

# 21. Error Handling

Errors shall be handled at appropriate architectural boundaries.

The system should distinguish between:

### Client Errors

Examples:

- Invalid input
- Unauthorized request
- Resource not found
- Permission denied

### Application Errors

Examples:

- Invalid business operation
- State transition violation

### Infrastructure Errors

Examples:

- Database unavailable
- Redis unavailable
- Qdrant unavailable
- Object storage unavailable
- LLM provider unavailable

Internal errors shall not expose sensitive implementation details to clients.

---

# 22. Testing Architecture

Testing shall exist at multiple levels.

```text
             Tests
               │
       ┌───────┼────────┐
       │       │        │
      Unit  Integration  E2E
       │       │        │
       ▼       ▼        ▼
    Business  Services  User
     Logic    + Infra   Flows
```

The project should avoid relying exclusively on end-to-end tests.

---

# 23. CI/CD Architecture

The initial CI pipeline should eventually execute:

```text
Pull Request
     │
     ▼
Install Dependencies
     │
     ▼
Lint
     │
     ▼
Format Check
     │
     ▼
Type Check
     │
     ▼
Unit Tests
     │
     ▼
Integration Tests
     │
     ▼
Build
```

Deployment will be added after the application architecture is stable.

---

# 24. Environment Architecture

The project should support separate configurations for:

```text
Development
Testing
Staging
Production
```

Each environment should have independent configuration and secrets.

---

# 25. Local Development

Local development should use Docker Compose for infrastructure dependencies.

Conceptually:

```text
Docker Compose
│
├── PostgreSQL
├── Redis
├── Qdrant
└── Object Storage
```

The API and worker may initially run directly from the developer environment or inside Docker depending on the development workflow.

---

# 26. Production Deployment

The production deployment architecture will initially favor simplicity.

A possible deployment model is:

```text
                    Internet
                       │
                       ▼
                Reverse Proxy
                       │
                       ▼
                 Next.js App
                       │
                       ▼
                 FastAPI API
                       │
            ┌──────────┼──────────┐
            │          │          │
            ▼          ▼          ▼
       PostgreSQL    Redis      Qdrant
            │          │
            │          ▼
            │        Worker
            │
            ▼
       Object Storage
```

The exact cloud provider and infrastructure services will be selected during the deployment phase.

---

# 27. Why Not Microservices?

The initial system will not use microservices.

The project has a relatively small domain and a single engineering team.

Microservices would introduce additional complexity including:

- Service discovery
- Network communication
- Distributed tracing
- Independent deployments
- More complicated local development
- Distributed failure modes
- More operational overhead

The modular monolith allows us to maintain clear boundaries while keeping deployment simple.

If the system grows, individual modules can later be extracted into services.

---

# 28. Evolution Path

The architecture is intentionally designed to evolve.

Initial:

```text
Modular Monolith
+
Background Worker
```

Possible future:

```text
API
│
├── Auth Service
├── Document Service
├── Retrieval Service
├── Generation Service
└── Billing Service
```

However, service extraction should only occur when justified by:

- Scale
- Team boundaries
- Deployment independence
- Reliability requirements
- Performance requirements

---

# 29. Architectural Principles

The following principles govern implementation.

### Principle 1 — Database as Source of Truth

PostgreSQL remains authoritative for relational application state.

### Principle 2 — Vector DB as Retrieval Infrastructure

Qdrant is responsible for vector search, not application ownership.

### Principle 3 — Object Storage for Files

Large binary documents should not be stored directly in PostgreSQL.

### Principle 4 — Async for Long Operations

Long-running ingestion tasks should run asynchronously.

### Principle 5 — Authorization Before Retrieval

Authorization must happen before data retrieval.

### Principle 6 — Tenant Scope Everywhere

Organization boundaries must propagate through the complete request lifecycle.

### Principle 7 — Infrastructure Behind Interfaces

Application logic should depend on abstractions where this improves testability and replaceability.

### Principle 8 — Avoid Premature Complexity

Infrastructure should be introduced because a requirement needs it, not because it is technologically interesting.

---

# 30. Initial Component Map

| Component            | Responsibility                          |
| -------------------- | --------------------------------------- |
| Next.js              | Web UI                                  |
| FastAPI              | HTTP API                                |
| Application Services | Business workflows                      |
| Domain Modules       | Business rules                          |
| PostgreSQL           | Relational source of truth              |
| Qdrant               | Vector retrieval                        |
| Redis                | Queue/cache/infrastructure coordination |
| Worker               | Async document processing               |
| Object Storage       | Original files                          |
| Embedding Provider   | Vector generation                       |
| LLM Provider         | Answer generation                       |

---

# 31. Architecture Status

This document represents the initial architecture proposal.

**Status: Draft — Pending Review**

Major architectural decisions shall be recorded separately as Architecture Decision Records (ADRs).
