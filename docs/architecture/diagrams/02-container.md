# C4 Level 2 — Container Diagram

## 1. Purpose

This diagram describes the major containers that make up the KnowledgeHub system.

Unlike the System Context Diagram, this level exposes the main technical building blocks of the system and the relationships between them.

The diagram intentionally focuses on architectural responsibilities rather than individual classes or implementation details.

---

# 2. Container Diagram

```mermaid
C4Container

title KnowledgeHub — Container Diagram

Person(user, "User", "A user who manages knowledge bases, uploads documents, and asks questions.")

Person(admin, "Organization Administrator", "An organization administrator who manages members, knowledge bases, documents, and organization settings.")

System_Boundary(knowledgehub, "KnowledgeHub") {

    Container(frontend, "Web Frontend", "Web Application", "Provides the user interface for authentication, knowledge-base management, document management, and RAG conversations.")

    Container(api, "API", "FastAPI / Python", "Modular monolith responsible for authentication, authorization, business logic, REST APIs, and orchestration.")

    Container(worker, "Document Processing Worker", "Python Worker", "Processes document ingestion jobs asynchronously, including extraction, chunking, embedding, and vector indexing.")

    ContainerDb(postgres, "PostgreSQL", "PostgreSQL", "Primary system of record for users, organizations, memberships, knowledge bases, documents, conversations, messages, and audit data.")

    ContainerDb(redis, "Redis", "Redis", "Provides background job queue infrastructure and temporary application state where required.")

    ContainerDb(qdrant, "Qdrant", "Qdrant", "Stores vector embeddings and supports semantic retrieval with metadata filtering.")

    ContainerDb(storage, "Object Storage", "S3-compatible storage", "Stores original uploaded documents and other large binary objects.")
}

System_Ext(llm, "LLM Provider", "External AI provider used to generate responses.")

System_Ext(embedding, "Embedding Provider", "External service or model used to generate vector embeddings.")

System_Ext(email, "Email Provider", "External transactional email service.")

Rel(user, frontend, "Uses", "HTTPS")

Rel(admin, frontend, "Uses", "HTTPS")

Rel(frontend, api, "Calls", "HTTPS / JSON")

Rel(api, postgres, "Reads and writes application data", "SQL")

Rel(api, redis, "Enqueues background jobs", "Redis protocol")

Rel(api, storage, "Uploads and accesses documents", "S3 API")

Rel(api, qdrant, "Performs vector search", "HTTP/gRPC")

Rel(api, llm, "Generates AI responses", "HTTPS")

Rel(api, email, "Sends transactional emails", "HTTPS/SMTP")

Rel(worker, redis, "Consumes document processing jobs", "Redis protocol")

Rel(worker, postgres, "Reads and updates document state", "SQL")

Rel(worker, storage, "Reads original documents", "S3 API")

Rel(worker, embedding, "Generates embeddings", "HTTPS")

Rel(worker, qdrant, "Indexes document vectors", "HTTP/gRPC")

Rel(worker, postgres, "Stores processing metadata", "SQL")
```

---

# 3. Containers

## 3.1 Web Frontend

The Web Frontend provides the primary user interface.

Responsibilities include:

* Authentication screens
* Organization selection
* Knowledge base management
* Document upload
* Document processing status
* Search and chat
* Conversation history
* Administrative interfaces
* Error and loading states

The frontend communicates with the backend through the API.

```text
User
  │
  ▼
Web Frontend
  │
  ▼
API
```

The frontend must not directly access PostgreSQL, Qdrant, Redis, or object storage credentials.

---

# 3.2 API

The API is the primary backend application.

It is implemented as a **Modular Monolith**.

Responsibilities include:

* Authentication
* Authorization
* Tenant isolation
* Organization management
* Membership management
* Knowledge base management
* Document management
* Conversation management
* Retrieval orchestration
* LLM orchestration
* API validation
* Business rules

The API is not responsible for performing long-running document processing synchronously.

Instead, it creates background jobs.

---

# 3.3 Document Processing Worker

The worker executes asynchronous document-processing jobs.

Responsibilities include:

```text
Document
    ↓
Text Extraction
    ↓
Cleaning
    ↓
Chunking
    ↓
Embedding
    ↓
Qdrant Indexing
```

The worker is intentionally separated from the API runtime.

This provides:

* Failure isolation
* Independent concurrency
* Retry support
* Resource isolation
* Future horizontal scaling

---

# 3.4 PostgreSQL

PostgreSQL is the authoritative system of record.

It stores structured application state.

Examples include:

```text
Users
Organizations
Memberships
Roles
Knowledge Bases
Documents
Conversations
Messages
Audit Logs
```

PostgreSQL does not store the original PDF files.

It stores references to them.

For example:

```text
document.storage_key
```

---

# 3.5 Redis

Redis provides infrastructure for asynchronous processing.

Its primary initial responsibility is:

```text
API
 │
 ▼
Redis Queue
 │
 ▼
Worker
```

Redis is not the source of truth for document state.

The authoritative processing state remains in PostgreSQL.

Redis may also be used for carefully selected temporary application state in the future, but such use must be explicit.

---

# 3.6 Qdrant

Qdrant is responsible for vector storage and semantic retrieval.

It stores:

```text
Vector
+
Retrieval Metadata
```

Examples of metadata include:

```text
organization_id
knowledge_base_id
document_id
chunk_id
```

Qdrant is not the authoritative source of document ownership or application state.

---

# 3.7 Object Storage

Object Storage stores original uploaded files.

Examples:

```text
PDF
DOCX
TXT
```

The initial development environment will use an S3-compatible implementation.

The application communicates with it through an internal storage abstraction.

---

# 3.8 LLM Provider

The LLM provider generates the final natural-language response.

The API orchestrates the RAG process:

```text
Question
   ↓
Retrieve Context
   ↓
Build Prompt
   ↓
LLM Provider
   ↓
Answer
```

The provider does not determine authorization or tenant access.

---

# 3.9 Embedding Provider

The embedding provider generates vector representations.

It is used in two primary workflows.

### Document ingestion

```text
Chunk
  ↓
Embedding
  ↓
Qdrant
```

### Query retrieval

```text
Question
  ↓
Embedding
  ↓
Qdrant Search
```

The implementation should be hidden behind an embedding abstraction.

---

# 3.10 Email Provider

The email provider handles transactional emails such as:

* Organization invitations
* Email verification
* Password reset
* Security notifications

The exact provider is intentionally not fixed at the architecture level.

---

# 4. Primary Request Flow

A typical user request follows:

```text
User
 │
 ▼
Web Frontend
 │
 │ HTTPS
 ▼
API
 │
 ├── Authenticate
 ├── Authorize
 ├── Validate
 ├── Execute business logic
 │
 └── PostgreSQL
```

The API is therefore the main entry point into the system.

---

# 5. Document Upload Flow

```text
User
 │
 ▼
Frontend
 │
 ▼
API
 │
 ├── Validate file
 │
 ├── Store original file
 │       │
 │       ▼
 │   Object Storage
 │
 ├── Create PostgreSQL document record
 │
 └── Enqueue processing job
         │
         ▼
       Redis
         │
         ▼
       Worker
```

The API can return before document processing finishes.

---

# 6. Document Processing Flow

The worker executes:

```text
Redis
 │
 ▼
Worker
 │
 ├── Read Document Metadata
 │       │
 │       ▼
 │   PostgreSQL
 │
 ├── Download Original File
 │       │
 │       ▼
 │   Object Storage
 │
 ├── Extract Text
 │
 ├── Clean Text
 │
 ├── Create Chunks
 │
 ├── Generate Embeddings
 │       │
 │       ▼
 │   Embedding Provider
 │
 ├── Store Vectors
 │       │
 │       ▼
 │     Qdrant
 │
 └── Update Document Status
         │
         ▼
      PostgreSQL
```

---

# 7. RAG Query Flow

A typical question-answering request follows:

```text
User
 │
 ▼
Frontend
 │
 ▼
API
 │
 ├── Authenticate
 │
 ├── Authorize
 │
 ├── Generate query embedding
 │        │
 │        ▼
 │   Embedding Provider
 │
 ├── Search Qdrant
 │
 ├── Retrieve relevant chunks
 │
 ├── Build context
 │
 ├── Call LLM
 │        │
 │        ▼
 │   LLM Provider
 │
 ├── Store conversation
 │        │
 │        ▼
 │    PostgreSQL
 │
 └── Return answer + citations
```

---

# 8. Authorization Boundary

The API is responsible for authorization.

The frontend must not be trusted to provide valid tenant information.

Conceptually:

```text
Authenticated User
        │
        ▼
API
        │
        ├── User Identity
        │
        ├── Organization Membership
        │
        ├── Role / Permissions
        │
        ▼
Authorized Resource Access
```

For example, a request to retrieve documents must be scoped to an organization and knowledge base that the authenticated user is authorized to access.

---

# 9. Tenant Isolation

Tenant isolation applies across the application.

A typical flow is:

```text
Authenticated User
       │
       ▼
Organization Membership
       │
       ▼
Knowledge Base
       │
       ▼
Documents
       │
       ▼
Vector Retrieval
```

The organization scope must be enforced at the application level and reflected in retrieval filters.

For example:

```text
Qdrant filter:

organization_id = current_organization_id
knowledge_base_id = current_knowledge_base_id
```

The values are derived from authorized application context.

---

# 10. Trust Boundaries

The main trust boundaries are:

```text
External Client
      │
      ▼
┌──────────────────────┐
│      KnowledgeHub    │
│                      │
│ Frontend             │
│ API                  │
│ Worker               │
└──────────────────────┘
      │
      ├──────────────► PostgreSQL
      ├──────────────► Redis
      ├──────────────► Qdrant
      ├──────────────► Object Storage
      ├──────────────► LLM Provider
      ├──────────────► Embedding Provider
      └──────────────► Email Provider
```

Credentials for infrastructure services must never be exposed to the frontend.

---

# 11. Availability Considerations

The API and worker are independent runtime processes.

Therefore:

```text
API
│
├── Can remain available
│
└── While worker jobs are processing
```

If a worker temporarily fails:

```text
Worker
   ↓
Unavailable
```

the API can continue accepting new document uploads, assuming the queue infrastructure remains available.

Queued work can be processed when the worker recovers.

---

# 12. Scaling Model

The architecture supports independent scaling.

For example:

```text
High API traffic
      │
      ▼
Scale API instances
```

While:

```text
Large document workload
      │
      ▼
Scale Worker instances
```

Similarly:

```text
Large vector workload
      │
      ▼
Scale Qdrant infrastructure
```

This is one of the main reasons for using separate workers and a dedicated vector database.

---

# 13. Deployment Model

The local development environment is expected to contain:

```text
Docker Compose
│
├── Frontend
├── API
├── Worker
├── PostgreSQL
├── Redis
├── Qdrant
└── MinIO
```

Production deployment may use managed infrastructure for some or all of these services.

The application architecture should remain independent from the exact deployment provider.

---

# 14. Important Architectural Boundaries

The following boundaries are intentional:

### Frontend

```text
Frontend → API
```

Not:

```text
Frontend → PostgreSQL
Frontend → Qdrant
Frontend → Redis
```

---

### API

```text
API → Business Modules
```

Not:

```text
API → Arbitrary Database Tables
```

The API should access persistence through appropriate application/repository boundaries.

---

### Worker

```text
Worker → Processing Pipeline
```

Not:

```text
Worker → Frontend
```

---

### Qdrant

```text
Qdrant → Vector Retrieval
```

Not:

```text
Qdrant → Source of Truth
```

---

### Object Storage

```text
Object Storage → Original Files
```

Not:

```text
Object Storage → Application Business State
```

---

# 15. Architectural Summary

KnowledgeHub is composed of the following major containers:

| Container      | Primary Responsibility           |
| -------------- | -------------------------------- |
| Web Frontend   | User interface                   |
| API            | Business logic and HTTP API      |
| Worker         | Asynchronous document processing |
| PostgreSQL     | Authoritative application state  |
| Redis          | Background job infrastructure    |
| Qdrant         | Vector storage and retrieval     |
| Object Storage | Original documents               |

External dependencies include:

| External System    | Responsibility      |
| ------------------ | ------------------- |
| LLM Provider       | Response generation |
| Embedding Provider | Vector generation   |
| Email Provider     | Transactional email |

---

# 16. Architectural Principles

The container architecture follows these principles:

1. **The API is the primary application boundary.**
2. **PostgreSQL is the source of truth for business state.**
3. **Qdrant is specialized for vector retrieval.**
4. **Object storage owns original document files.**
5. **Redis is infrastructure, not business state.**
6. **Document processing is asynchronous.**
7. **Frontend clients never access infrastructure databases directly.**
8. **Tenant isolation is enforced by the backend.**
9. **External AI providers are behind application abstractions.**
10. **Components should be replaceable without rewriting business logic.**

---

# 17. Next Level

The next C4 level will zoom into the:

> **API Container**

We will design its internal components and module boundaries.

The initial component structure will cover areas such as:

```text
API
│
├── Authentication
├── Organizations
├── Memberships
├── Knowledge Bases
├── Documents
├── Conversations
├── RAG
└── Administration
```

This will become the bridge between the architecture documentation and the actual Python project structure.
