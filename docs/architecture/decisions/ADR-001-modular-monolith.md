# ADR-001 — Modular Monolith Architecture

**Decision Type:** Architecture

---

## 1. Context

KnowledgeHub is a multi-tenant SaaS application that provides knowledge-base management and RAG-powered document search and chat.

The system contains several logical areas:

* Authentication
* Organizations
* Memberships
* Knowledge Bases
* Documents
* Document Processing
* Conversations
* Retrieval
* RAG
* Administration

The system is intended to be:

* Production-oriented
* Secure
* Maintainable
* Testable
* Well documented
* Extensible
* Suitable for future scaling

However, the initial project will be developed and operated by a small engineering team.

We therefore need an architecture that provides strong internal boundaries without introducing unnecessary operational complexity.

---

# 2. Problem

We need to decide whether the initial backend should be implemented as:

1. A monolith
2. A modular monolith
3. Microservices

The decision will affect:

* Development complexity
* Deployment complexity
* Testing
* Local development
* Observability
* Scalability
* Team productivity
* Future architecture evolution

---

# 3. Options Considered

## Option A — Traditional Monolith

A single application with relatively loose internal boundaries.

### Advantages

* Very simple deployment
* Easy local development
* Simple communication between modules
* Low infrastructure overhead

### Disadvantages

* Business logic can become tightly coupled
* Boundaries between domains can become unclear
* Large codebase can become difficult to maintain
* Future extraction into services becomes harder

---

## Option B — Modular Monolith

A single deployable backend containing clearly separated modules with explicit responsibilities and boundaries.

Conceptually:

```text
Backend
│
├── auth
├── organizations
├── memberships
├── knowledge_bases
├── documents
├── conversations
├── rag
└── administration
```

Each module owns its application logic and related components.

### Advantages

* Simple deployment
* Simple local development
* Low network overhead
* Easy testing
* Clear code organization
* Strong separation of responsibilities
* Easier future migration to microservices
* Lower infrastructure complexity

### Disadvantages

* Requires discipline to maintain boundaries
* Modules still share the same runtime
* A serious application-level failure can affect the whole backend
* Independent deployment of modules is not possible initially

---

## Option C — Microservices

Each major domain would be implemented as an independently deployable service.

Example:

```text
API Gateway
    │
    ├── Auth Service
    ├── Organization Service
    ├── Document Service
    ├── Retrieval Service
    └── RAG Service
```

### Advantages

* Independent deployment
* Independent scaling
* Strong service boundaries
* Suitable for very large systems and teams

### Disadvantages

* Considerably higher operational complexity
* Network communication between services
* Distributed failure modes
* More complicated testing
* More complicated local development
* Distributed tracing requirements
* More infrastructure
* Higher deployment and maintenance costs

---

# 4. Decision

We will use a:

> **Modular Monolith Architecture**

for the initial KnowledgeHub backend.

The application will be deployed as a single primary API application while maintaining strong internal module boundaries.

Long-running document-processing workloads will be handled by separate background workers.

Therefore, the initial runtime architecture is:

```text
                    ┌───────────────┐
                    │    Frontend   │
                    └───────┬───────┘
                            │
                            ▼
                    ┌───────────────┐
                    │   FastAPI     │
                    │ Modular       │
                    │ Monolith      │
                    └───────┬───────┘
                            │
                ┌───────────┼───────────┐
                │           │           │
                ▼           ▼           ▼
           PostgreSQL     Redis       Qdrant
                            │
                            ▼
                         Worker
```

---

# 5. Module Boundaries

The backend will initially contain modules approximately corresponding to:

```text
src/
├── auth/
├── organizations/
├── memberships/
├── knowledge_bases/
├── documents/
├── conversations/
├── rag/
└── administration/
```

The exact directory structure may evolve during implementation.

The important requirement is that each module has a clear responsibility.

---

# 6. Dependency Rules

Modules should avoid directly accessing the internal implementation details of other modules.

For example:

```text
RAG
```

should not directly manipulate internal database models belonging to:

```text
Knowledge Bases
```

Instead, communication should happen through clearly defined application interfaces or services.

Conceptually:

```text
RAG Module
    │
    ▼
Knowledge Base Interface
    │
    ▼
Knowledge Base Module
```

---

# 7. Database Ownership

Although the application initially uses a single PostgreSQL database, logical ownership of data shall remain modular.

For example:

```text
Auth
    → users

Organizations
    → organizations

Memberships
    → memberships

Knowledge Bases
    → knowledge_bases

Documents
    → documents

Conversations
    → conversations
    → messages
```

Sharing a database does not mean that every module may freely manipulate every table.

---

# 8. Background Worker Boundary

Document ingestion is intentionally separated from the synchronous API process.

The worker will execute operations such as:

```text
PDF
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

The worker may share application modules with the API, but it will execute independently.

This gives the system an early scaling boundary without introducing full microservices.

---

# 9. Consequences

## Positive Consequences

### Simpler Development

Developers can run the system locally without managing a large number of services.

### Lower Operational Cost

The initial deployment requires fewer independently managed services.

### Easier Testing

Modules can be tested without network calls between internal services.

### Clear Architecture

The codebase can maintain explicit domain boundaries from the beginning.

### Future Scalability

Individual modules can later be extracted when there is a real need.

---

## Negative Consequences

### Shared Runtime

A runtime-level failure may affect multiple modules.

### Shared Deployment

All modules are initially deployed together.

### Boundary Discipline

Developers must actively prevent modules from becoming tightly coupled.

### Future Extraction Work

If a module is later extracted into a service, additional work will be required.

---

# 10. Migration Path

If the system grows significantly, modules may be extracted selectively.

For example:

```text
Initial

Modular Monolith
│
├── Documents
├── RAG
└── Auth
```

Could eventually become:

```text
                    API Gateway
                         │
             ┌───────────┼───────────┐
             │           │           │
             ▼           ▼           ▼
          Auth       Documents      RAG
         Service      Service      Service
```

Extraction should only happen when justified by measurable requirements.

Possible triggers include:

* Independent scaling requirements
* Independent deployment requirements
* Team ownership boundaries
* Performance bottlenecks
* Reliability isolation requirements
* Significant domain complexity

---

# 11. Rejected Alternative

Microservices are rejected for the initial implementation.

This is not a rejection of microservices as an architectural pattern.

It is a decision to avoid introducing distributed-system complexity before the project requires it.

---

# 12. Decision Summary

| Criterion                     | Monolith |   Modular Monolith | Microservices |
| ----------------------------- | -------: | -----------------: | ------------: |
| Development simplicity        |     High |               High |           Low |
| Operational simplicity        |     High |               High |           Low |
| Code organization             |   Medium |               High |          High |
| Testing simplicity            |     High |               High |    Medium/Low |
| Initial scalability           |   Medium |               High |          High |
| Infrastructure cost           |      Low |         Low/Medium |          High |
| Future extraction             |      Low |               High |           N/A |
| Suitable for KnowledgeHub MVP |      Yes | **Yes — Selected** |            No |

---

# 13. Final Decision

**KnowledgeHub will use a Modular Monolith architecture with independent background workers.**

This decision will be revisited only if measurable project requirements justify a change.

**Status: Accepted**
