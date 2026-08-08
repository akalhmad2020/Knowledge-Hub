# ADR-003 — Qdrant as Vector Database


**Decision Type:** Architecture / AI Infrastructure

---

# 1. Context

KnowledgeHub is a RAG-based SaaS application.

The system needs to perform semantic retrieval over document chunks.

The retrieval workflow includes:

```text
User Question
      │
      ▼
Query Embedding
      │
      ▼
Vector Search
      │
      ▼
Candidate Chunks
      │
      ▼
Filtering / Reranking
      │
      ▼
Context
```

The application therefore requires a system capable of:

* Storing embeddings
* Performing similarity search
* Filtering by metadata
* Supporting growing vector collections
* Providing predictable retrieval performance
* Integrating cleanly with the RAG pipeline

Two primary approaches were considered:

1. PostgreSQL + pgvector
2. Qdrant

---

# 2. Problem

We need to select the initial vector search technology for KnowledgeHub.

The decision should consider:

* Retrieval performance
* Metadata filtering
* Developer experience
* RAG integration
* Scalability
* Operational complexity
* Cost
* Maintainability
* Future extensibility

---

# 3. Options Considered

## Option A — PostgreSQL + pgvector

PostgreSQL can store vectors using the `pgvector` extension.

The architecture would become:

```text
PostgreSQL
│
├── Application Data
├── Document Metadata
├── Conversations
├── Messages
└── Embeddings
```

### Advantages

* One primary database
* Simpler infrastructure
* Transactions can cover relational and vector metadata
* Easier local development
* Fewer services to operate
* Useful for smaller RAG applications

### Disadvantages

* Vector workloads share resources with transactional workloads
* Vector-specific capabilities are less specialized than a dedicated vector database
* Large vector workloads may compete with application queries
* Scaling vector workloads independently is less straightforward

---

# 4. Option B — Qdrant

Qdrant is a dedicated vector search engine.

The architecture becomes:

```text
PostgreSQL
    │
    ├── Application State
    └── Document Metadata

Qdrant
    │
    └── Embeddings + Retrieval Metadata
```

### Advantages

* Specialized for vector search
* Designed around similarity search
* Strong metadata filtering capabilities
* Clear separation between transactional and retrieval workloads
* Independent scaling of vector infrastructure
* Natural fit for RAG workloads

### Disadvantages

* Additional infrastructure
* Additional operational complexity
* Requires consistency between PostgreSQL and Qdrant
* Another system that must be backed up and monitored
* Local development requires another service

---

# 5. Decision

We will use:

> **Qdrant as the primary vector database for KnowledgeHub.**

PostgreSQL remains the system of record for application state.

Qdrant will be responsible for vector retrieval.

Object storage will remain responsible for original document files.

The resulting architecture is:

```text
                         KnowledgeHub
                              │
             ┌────────────────┼────────────────┐
             │                │                │
             ▼                ▼                ▼
        PostgreSQL         Qdrant        Object Storage
        Application        Vector            Original
           State           Search             Files
```

---

# 6. Why Qdrant?

## 6.1 Specialized Vector Workload

The primary purpose of Qdrant in this architecture is semantic retrieval.

This allows vector workloads to remain conceptually separated from transactional application workloads.

---

## 6.2 Metadata Filtering

Tenant isolation requires retrieval to be scoped.

For example:

```text
organization_id = current_organization
knowledge_base_id = current_knowledge_base
```

The vector search must therefore support filtering in addition to similarity search.

Conceptually:

```text
query_vector
    +
organization_id filter
    +
knowledge_base_id filter
    +
optional document filter
```

This is an important requirement for KnowledgeHub.

---

## 6.3 Independent Scaling

As the number of document chunks increases, vector retrieval may grow independently from normal application traffic.

Using Qdrant gives us a potential scaling boundary:

```text
API workload
     │
     ▼
PostgreSQL

RAG retrieval workload
     │
     ▼
Qdrant
```

This is useful if vector search becomes a significant portion of system resource consumption.

---

## 6.4 Architectural Separation

The system has different types of data with different responsibilities.

```text
PostgreSQL
    → Who owns the document?

Qdrant
    → Which chunks are semantically relevant?

Object Storage
    → Where is the original PDF?
```

Keeping these responsibilities separate makes the architecture easier to reason about.

---

# 7. Qdrant Data Model

Qdrant will store vectors representing document chunks.

A conceptual point may contain:

```text
Point
├── id
├── vector
└── payload
```

The payload may contain information such as:

```text
organization_id
knowledge_base_id
document_id
chunk_id
chunk_index
```

The exact payload schema will be defined during the data-modeling phase.

---

# 8. PostgreSQL Remains the Source of Truth

Qdrant must not become the authoritative database for application state.

For example, the authoritative document record remains in PostgreSQL:

```text
documents
├── id
├── organization_id
├── knowledge_base_id
├── filename
├── status
├── storage_key
├── created_at
└── updated_at
```

Qdrant stores the retrieval representation of that document.

---

# 9. Relationship Between PostgreSQL and Qdrant

The relationship is conceptually:

```text
PostgreSQL

Document
   │
   └── Document ID
          │
          ▼
       Qdrant
          │
          └── Vector Points
```

Qdrant should contain identifiers that allow the application to map retrieved chunks back to authoritative application records.

---

# 10. Consistency Model

PostgreSQL and Qdrant are separate systems.

Therefore, we cannot assume a single ACID transaction spanning both systems.

Document ingestion will use an asynchronous workflow.

Example:

```text
Document Created
      │
      ▼
PostgreSQL
status = PROCESSING
      │
      ▼
Generate Chunks
      │
      ▼
Generate Embeddings
      │
      ▼
Upsert Vectors
      │
      ▼
Qdrant Success
      │
      ▼
PostgreSQL
status = READY
```

If Qdrant indexing fails:

```text
PostgreSQL
status = FAILED
```

The job can then be retried according to the processing policy.

---

# 11. Idempotency

Vector indexing operations should be designed to be idempotent.

If a document-processing job is retried, the system should not create uncontrolled duplicate vector representations.

Conceptually:

```text
Document Chunk ID
        │
        ▼
Deterministic Vector Point ID
```

The exact identifier strategy will be defined during implementation.

---

# 12. Tenant Isolation

Tenant isolation must also exist inside Qdrant.

A retrieval operation must always include the appropriate organization scope.

Conceptually:

```text
search(
    vector=query_embedding,
    filter={
        organization_id: current_organization_id,
        knowledge_base_id: current_knowledge_base_id
    }
)
```

The application must never rely on the client to provide a trustworthy organization identifier.

The organization scope must be derived from authenticated and authorized application context.

---

# 13. Deleted Resources

Soft-deleted Knowledge Bases must not normally participate in retrieval.

The retrieval layer must ensure that vectors belonging to inactive resources are excluded.

The exact strategy may be one of:

```text
Option A:
Delete vectors when the Knowledge Base is deleted.

Option B:
Mark vectors as inactive.

Option C:
Filter against authoritative state before retrieval.
```

The initial implementation should favor explicit lifecycle management so stale vectors cannot accidentally become retrievable.

The final implementation will be defined during the document lifecycle design.

---

# 14. Why Not Use PostgreSQL + pgvector?

`pgvector` is a legitimate alternative.

For a smaller RAG system, PostgreSQL + pgvector could be an excellent architectural choice.

For example:

```text
PostgreSQL
├── Users
├── Organizations
├── Documents
├── Conversations
├── Messages
└── Vectors
```

This would reduce infrastructure complexity.

However, KnowledgeHub is intentionally being designed as a production-oriented RAG platform where vector retrieval is a first-class workload.

We therefore prefer explicit separation between:

```text
Transactional Workload
        │
        ▼
PostgreSQL

Vector Retrieval Workload
        │
        ▼
Qdrant
```

This provides a clearer scaling and operational boundary.

---

# 15. Why Not Use a Generic Vector Database Without Filtering?

Tenant-aware filtering is a fundamental security requirement.

A vector database that only performs similarity search without reliable metadata filtering would not satisfy the architecture requirements.

Qdrant is selected partly because filtering is a first-class part of the retrieval design.

---

# 16. Consequences

## Positive Consequences

### Specialized Retrieval

The vector workload is handled by a system designed specifically for vector search.

### Independent Scaling

Vector infrastructure can potentially scale separately from the relational database.

### Clear Responsibilities

Each persistence technology has a clear purpose.

### Strong RAG Foundation

The architecture can later support:

* Hybrid retrieval
* Metadata filtering
* Reranking
* Multiple embedding models
* Retrieval evaluation
* Larger vector collections

---

## Negative Consequences

### Additional Infrastructure

Qdrant becomes another service to deploy and monitor.

### Consistency Complexity

PostgreSQL and Qdrant must be kept logically synchronized.

### Operational Cost

Production infrastructure has another persistent component.

### Backup Requirements

Qdrant data must be included in the recovery strategy.

---

# 17. Operational Requirements

Because Qdrant becomes a production dependency, the system must eventually provide:

* Health checks
* Monitoring
* Backup strategy
* Recovery procedure
* Connection configuration
* Authentication where applicable
* Resource limits

---

# 18. Future Evaluation

This decision may be revisited if:

* Vector workload remains very small
* Operational simplicity becomes more important
* PostgreSQL + pgvector satisfies all measured requirements
* Infrastructure cost needs to be reduced
* Deployment architecture changes

A future migration from Qdrant to pgvector should be considered a deliberate architectural change and documented with a new ADR.

---

# 19. Decision Summary

| Criterion                  | PostgreSQL + pgvector |       Qdrant |
| -------------------------- | --------------------: | -----------: |
| Infrastructure simplicity  |             Excellent |         Good |
| Relational data            |             Excellent |         Poor |
| Vector specialization      |                  Good |    Excellent |
| Metadata filtering         |                  Good |    Excellent |
| Independent vector scaling |               Limited |    Excellent |
| RAG-oriented architecture  |                  Good |    Excellent |
| Operational complexity     |                   Low |       Medium |
| KnowledgeHub fit           |                  Good | **Selected** |

---

# 20. Final Decision

**Qdrant is the selected vector database for KnowledgeHub.**

The responsibilities are:

```text
PostgreSQL
    → Authoritative application state

Qdrant
    → Vector embeddings and retrieval

Object Storage
    → Original documents
```

This separation is intentional and forms a core part of the KnowledgeHub architecture.

**Status: Accepted**
