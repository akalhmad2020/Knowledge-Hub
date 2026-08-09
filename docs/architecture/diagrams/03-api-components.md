# C4 Level 3 — API Components

## 1. Purpose

This diagram describes the internal components of the KnowledgeHub API container.

The API is implemented as a modular monolith.

The purpose of this level is to define clear business boundaries before implementation begins.

The architecture should make it possible to:

* Understand each module independently
* Change one business area without affecting unrelated areas
* Test modules independently
* Enforce authorization consistently
* Prevent uncontrolled dependencies
* Scale the codebase as the product grows

---

# 2. API Component Diagram

```mermaid
C4Component

title KnowledgeHub API — Component Diagram

Container_Boundary(api, "KnowledgeHub API") {

    Component(api_routes, "API Routes", "FastAPI", "HTTP endpoints, request validation, response serialization, and API-level concerns.")

    Component(auth, "Authentication", "Application Module", "Handles user authentication, sessions/tokens, password flows, and identity verification.")

    Component(authorization, "Authorization", "Application Module", "Evaluates roles, permissions, organization membership, and resource access.")

    Component(organization, "Organization Module", "Application Module", "Manages organizations, memberships, invitations, and organization settings.")

    Component(knowledge_base, "Knowledge Base Module", "Application Module", "Manages knowledge bases and their configuration.")

    Component(document, "Document Module", "Application Module", "Manages document lifecycle, uploads, metadata, processing status, and document access.")

    Component(rag, "RAG Module", "Application Module", "Coordinates retrieval, context construction, citations, and LLM interaction.")

    Component(conversation, "Conversation Module", "Application Module", "Manages conversations, messages, persistence, and conversation history.")

    Component(audit, "Audit Module", "Application Module", "Records security-sensitive and administrative actions.")

    Component(job_dispatcher, "Job Dispatcher", "Infrastructure Adapter", "Creates asynchronous document-processing jobs.")

    Component(storage, "Object Storage Adapter", "Infrastructure Adapter", "Provides application-level access to S3-compatible object storage.")

    Component(vector_store, "Vector Store Adapter", "Infrastructure Adapter", "Provides vector search and indexing operations.")

    Component(llm, "LLM Adapter", "Infrastructure Adapter", "Provides a provider-independent interface for LLM generation.")

    Component(embedding, "Embedding Adapter", "Infrastructure Adapter", "Provides a provider-independent interface for embedding generation.")

    Component(email, "Email Adapter", "Infrastructure Adapter", "Provides transactional email functionality.")

    Component(repositories, "Persistence Layer", "Infrastructure Adapter", "Provides database access through repositories and persistence abstractions.")
}

ContainerDb_Ext(postgres, "PostgreSQL", "PostgreSQL", "Primary application database.")

ContainerDb_Ext(redis, "Redis", "Redis", "Background job infrastructure.")

ContainerDb_Ext(qdrant, "Qdrant", "Qdrant", "Vector database.")

System_Ext(storage_system, "Object Storage", "S3-compatible object storage.")

System_Ext(llm_provider, "LLM Provider", "External LLM service.")

System_Ext(embedding_provider, "Embedding Provider", "Embedding model/service.")

System_Ext(email_provider, "Email Provider", "Transactional email provider.")

Rel(api_routes, auth, "Uses")
Rel(api_routes, authorization, "Uses")

Rel(api_routes, organization, "Routes requests to")
Rel(api_routes, knowledge_base, "Routes requests to")
Rel(api_routes, document, "Routes requests to")
Rel(api_routes, rag, "Routes requests to")
Rel(api_routes, conversation, "Routes requests to")

Rel(organization, authorization, "Checks access through")
Rel(knowledge_base, authorization, "Checks access through")
Rel(document, authorization, "Checks access through")
Rel(rag, authorization, "Checks access through")
Rel(conversation, authorization, "Checks access through")

Rel(organization, repositories, "Persists data through")
Rel(knowledge_base, repositories, "Persists data through")
Rel(document, repositories, "Persists data through")
Rel(conversation, repositories, "Persists data through")
Rel(audit, repositories, "Persists audit records through")

Rel(document, storage, "Stores and retrieves files through")
Rel(document, job_dispatcher, "Dispatches processing jobs through")

Rel(rag, vector_store, "Retrieves relevant chunks through")
Rel(rag, llm, "Generates responses through")

Rel(document, audit, "Records important actions")
Rel(organization, audit, "Records administrative actions")
Rel(auth, audit, "Records security-sensitive actions")

Rel(job_dispatcher, redis, "Enqueues jobs")
Rel(repositories, postgres, "Reads and writes", "SQL")

Rel(storage, storage_system, "Stores and retrieves objects", "S3 API")
Rel(vector_store, qdrant, "Searches and indexes vectors", "HTTP/gRPC")
Rel(llm, llm_provider, "Generates responses", "HTTPS")
Rel(embedding, embedding_provider, "Generates embeddings", "HTTPS")
Rel(email, email_provider, "Sends emails", "HTTPS/SMTP")
```

---

# 3. Architectural Structure

The API is divided into three conceptual areas:

```text
API
│
├── Application / Business Modules
│
├── Infrastructure Adapters
│
└── API Boundary
```

This separation is intentional.

---

# 4. API Boundary

## API Routes

The API routes are responsible for translating HTTP requests into application operations.

They handle:

* HTTP methods
* URL paths
* Request validation
* Authentication extraction
* Response serialization
* HTTP status codes
* API error mapping

They should **not contain business logic**.

Bad:

```python
@router.post("/documents")
async def upload_document(...):
    # 100 lines of business logic
```

Preferred:

```python
@router.post("/documents")
async def upload_document(...):
    return await document_service.create(...)
```

The route should remain thin.

---

# 5. Authentication

Authentication answers:

> Who is this user?

Responsibilities include:

* Login
* Logout
* Session/token handling
* Password management
* Email verification
* Identity extraction
* Authentication failure handling

Authentication should not determine whether the user can access a particular knowledge base.

That belongs to authorization.

---

# 6. Authorization

Authorization answers:

> Is this authenticated user allowed to perform this action?

Examples:

```text
Can user X:
    create a knowledge base?

Can user X:
    access knowledge base Y?

Can user X:
    delete document Z?

Can user X:
    manage organization members?
```

Authorization depends on:

```text
User
 +
Organization Membership
 +
Role
 +
Resource
 +
Action
```

This separation between authentication and authorization is fundamental.

---

# 7. Organization Module

The Organization module manages the tenant boundary.

Responsibilities include:

* Organization creation
* Organization retrieval
* Organization updates
* Membership management
* Invitations
* Organization settings

Conceptually:

```text
Organization
│
├── Members
│
├── Knowledge Bases
│
└── Settings
```

The organization is a primary tenant boundary.

---

# 8. Knowledge Base Module

The Knowledge Base module manages logical collections of knowledge.

Example:

```text
Organization
│
├── HR Knowledge Base
├── Product Documentation
└── Internal Policies
```

Responsibilities include:

* Create knowledge base
* Update knowledge base
* List knowledge bases
* Archive knowledge base
* Configure retrieval-related settings

The module owns knowledge-base business rules.

---

# 9. Document Module

The Document module manages document lifecycle.

Responsibilities include:

* Upload
* Metadata
* Document status
* Processing state
* Deletion
* Restoration
* Access control
* Storage references

The module does not perform the complete processing pipeline itself.

Instead:

```text
Document Module
       │
       ▼
Job Dispatcher
       │
       ▼
Background Worker
```

This keeps synchronous API operations fast.

---

# 10. RAG Module

The RAG module coordinates question answering.

Its responsibilities include:

```text
User Question
      │
      ▼
Query Preparation
      │
      ▼
Embedding
      │
      ▼
Vector Retrieval
      │
      ▼
Context Construction
      │
      ▼
LLM
      │
      ▼
Answer + Citations
```

The RAG module should not know whether the LLM provider is OpenAI, Anthropic, DeepSeek, a local model, or another provider.

That responsibility belongs to the LLM adapter.

---

# 11. Conversation Module

The Conversation module manages conversational state.

Responsibilities include:

* Creating conversations
* Adding messages
* Retrieving conversation history
* Persisting assistant responses
* Associating conversations with knowledge bases
* Conversation authorization

Conceptually:

```text
Conversation
│
├── User Message
├── Assistant Message
├── User Message
└── Assistant Message
```

Conversation persistence belongs to PostgreSQL.

---

# 12. Audit Module

The Audit module records important security and administrative events.

Examples:

```text
User invited
Role changed
Document deleted
Knowledge base created
Authentication failure
API key created
```

The audit system should capture enough information to answer:

> Who did what, when, and to which resource?

Sensitive secrets must never be stored in audit logs.

---

# 13. Job Dispatcher

The Job Dispatcher provides an abstraction over the background queue.

The Document module should not directly depend on Redis.

Instead:

```text
Document Module
      │
      ▼
Job Dispatcher
      │
      ▼
Redis
```

This gives us the ability to replace the queue implementation later without rewriting document business logic.

---

# 14. Object Storage Adapter

The Object Storage Adapter provides a provider-independent interface.

For example:

```python
class ObjectStorage:
    async def upload(...):
        ...

    async def download(...):
        ...

    async def delete(...):
        ...

    async def exists(...):
        ...
```

The document module depends on this abstraction rather than directly importing an S3 or MinIO client.

---

# 15. Vector Store Adapter

The Vector Store Adapter hides Qdrant-specific details.

Conceptually:

```text
RAG Module
    │
    ▼
VectorStore
    │
    ▼
Qdrant
```

Possible operations include:

```python
search(...)
upsert(...)
delete(...)
```

This allows us to replace Qdrant in the future if required.

---

# 16. LLM Adapter

The RAG module should depend on an abstraction:

```python
class LLMProvider:
    async def generate(...):
        ...
```

The actual implementation could later be:

```text
LLMProvider
│
├── OpenAI
├── Anthropic
├── DeepSeek
└── Local Model
```

The business layer remains independent from the provider.

---

# 17. Embedding Adapter

Similarly:

```python
class EmbeddingProvider:
    async def embed_documents(...):
        ...

    async def embed_query(...):
        ...
```

Possible implementations:

```text
EmbeddingProvider
│
├── Hosted API
├── Sentence Transformers
└── Self-hosted model
```

---

# 18. Email Adapter

The Email Adapter hides provider-specific implementation.

Conceptually:

```text
Application
    │
    ▼
EmailService
    │
    ▼
Email Provider
```

The business modules should not directly call SMTP or a provider SDK.

---

# 19. Persistence Layer

The Persistence Layer provides database access.

Business modules should not contain arbitrary SQL everywhere.

Instead:

```text
Document Module
      │
      ▼
DocumentRepository
      │
      ▼
PostgreSQL
```

Repositories should be organized around meaningful domain operations.

For example:

```python
class DocumentRepository:

    async def create(...):
        ...

    async def get_by_id(...):
        ...

    async def update_status(...):
        ...

    async def soft_delete(...):
        ...
```

---

# 20. Dependency Direction

One of the most important rules in this architecture is dependency direction.

Conceptually:

```text
             API Routes
                 │
                 ▼
          Business Modules
                 │
                 ▼
            Interfaces
                 │
                 ▼
       Infrastructure Adapters
                 │
                 ▼
        External Systems
```

Business logic should not be tightly coupled to infrastructure implementations.

For example:

```text
GOOD

DocumentService
      │
      ▼
ObjectStorage interface
      │
      ▼
S3StorageAdapter
```

Instead of:

```text
BAD

DocumentService
      │
      ▼
boto3 / minio SDK directly
```

---

# 21. Module Dependency Rules

The following rules will guide implementation.

### Rule 1

API routes may call application modules.

### Rule 2

Application modules may depend on abstractions.

### Rule 3

Infrastructure implements those abstractions.

### Rule 4

Infrastructure must not contain business rules.

### Rule 5

Routes must remain thin.

### Rule 6

Repositories must not decide business authorization.

### Rule 7

Authorization must happen before protected resource access.

### Rule 8

External provider SDKs must remain behind adapters.

### Rule 9

Modules should communicate through explicit interfaces.

### Rule 10

Circular dependencies are prohibited.

---

# 22. Example: Document Upload

The complete flow becomes:

```text
HTTP Request
     │
     ▼
API Route
     │
     ▼
Document Module
     │
     ├── Authorization
     │
     ├── Validate document
     │
     ├── ObjectStorage.upload()
     │
     ├── DocumentRepository.create()
     │
     └── JobDispatcher.dispatch()
                │
                ▼
              Redis
```

The route does not know how the document is stored.

The document module does not know how Redis works.

The repository does not know anything about HTTP.

This separation is intentional.

---

# 23. Example: RAG Query

```text
HTTP Request
     │
     ▼
API Route
     │
     ▼
Conversation / RAG Module
     │
     ├── Authorization
     │
     ├── EmbeddingProvider
     │
     ├── VectorStore.search()
     │
     ├── Context Builder
     │
     ├── LLMProvider.generate()
     │
     └── ConversationRepository
```

The user receives:

```text
Answer
+
Citations
```

---

# 24. Why Modular Monolith?

KnowledgeHub will initially use a modular monolith instead of microservices.

The reason is deliberate.

We want:

* Simple deployment
* Simple local development
* Strong module boundaries
* Low operational complexity
* Easy debugging
* Ability to evolve later

The architecture should allow future extraction if a module becomes sufficiently independent.

For example:

```text
Current:

KnowledgeHub API
│
├── Documents
├── RAG
├── Conversations
└── Organizations
```

Potential future:

```text
KnowledgeHub
│
├── Core API
│
├── Document Processing Service
└── RAG Service
```

But we will **not** introduce microservices prematurely.

---

# 25. Component Summary

The API is composed of:

### Application Components

* Authentication
* Authorization
* Organization
* Knowledge Base
* Document
* RAG
* Conversation
* Audit

### Infrastructure Components

* Persistence Layer
* Job Dispatcher
* Object Storage Adapter
* Vector Store Adapter
* LLM Adapter
* Embedding Adapter
* Email Adapter

### API Boundary

* API Routes

---

# 26. Architectural Goal

The goal is not to create the maximum number of classes or folders.

The goal is:

> **Each component should have a clear responsibility and a reason to exist.**

We should avoid creating abstractions simply because a pattern suggests they exist.

The architecture should evolve based on actual requirements and complexity.

---

# 27. Next Step

The next implementation phase will translate this architecture into the Python project structure.

Before writing business code, we will define:

```text
backend/
├── app/
│   ├── api/
│   ├── modules/
│   ├── infrastructure/
│   ├── core/
│   └── ...
│
├── tests/
└── ...
```

We will then establish:

* Configuration
* Logging
* Error handling
* Dependency injection
* Database access
* Authentication foundations
* Testing conventions
* Code quality tooling

Only after these foundations are established will we begin implementing business features.
