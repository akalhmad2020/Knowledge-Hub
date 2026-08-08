# ADR-004 — Asynchronous Document Processing

**Status:** Accepted
**Date:** 2026-08-08
**Decision Type:** Architecture / Reliability

---

# 1. Context

KnowledgeHub allows users to upload documents that become searchable through the RAG system.

Document ingestion is not a single lightweight operation.

A typical ingestion pipeline may include:

```text
Upload
  │
  ▼
File Validation
  │
  ▼
Object Storage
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
Embedding Generation
  │
  ▼
Vector Indexing
  │
  ▼
Document Ready
```

Some of these operations can be computationally expensive or involve external services.

For example:

* Large PDF extraction
* OCR
* Embedding generation
* External embedding APIs
* Qdrant operations
* Future document processing extensions

Performing the entire pipeline inside an HTTP request would create reliability and scalability problems.

---

# 2. Problem

We need to determine how document processing should be executed.

The main options are:

1. Synchronous processing inside the API request
2. Background processing using a queue and worker

The solution should provide:

* Reliable processing
* Retry support
* Failure isolation
* Good API responsiveness
* Progress tracking
* Idempotency
* Future scalability

---

# 3. Options Considered

## Option A — Synchronous Processing

The API would process the document completely before returning a response.

Conceptually:

```text
POST /documents
      │
      ▼
Validate
      │
      ▼
Extract
      │
      ▼
Chunk
      │
      ▼
Embed
      │
      ▼
Index
      │
      ▼
HTTP Response
```

### Advantages

* Very simple architecture
* Easy to implement initially
* Easy to understand
* No queue infrastructure required

### Disadvantages

* Long HTTP requests
* Poor user experience
* Request timeout risk
* High API resource consumption
* Difficult retry handling
* Failures can leave partially processed data
* API workers become responsible for expensive workloads

---

# 4. Option B — Queue + Worker

The API accepts the document and creates an asynchronous processing job.

Conceptually:

```text
Client
  │
  ▼
FastAPI
  │
  ├── Store Document
  ├── Create Database Record
  └── Enqueue Job
             │
             ▼
           Redis
             │
             ▼
           Worker
             │
             ├── Extract
             ├── Chunk
             ├── Embed
             └── Index
```

The API can return immediately after the job is successfully created.

---

# 5. Decision

We will use:

> **Asynchronous document processing using a queue and background worker.**

The API will be responsible for accepting and validating requests.

The worker will be responsible for executing the long-running ingestion pipeline.

---

# 6. Initial Processing Lifecycle

A document will move through explicit processing states.

Initial conceptual state machine:

```text
                    ┌──────────────┐
                    │    CREATED   │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │   QUEUED     │
                    └──────┬───────┘
                           │
                           ▼
                    ┌──────────────┐
                    │  PROCESSING  │
                    └──────┬───────┘
                           │
                    ┌──────┴───────┐
                    │              │
                    ▼              ▼
               ┌─────────┐   ┌─────────┐
               │  READY  │   │ FAILED  │
               └─────────┘   └────┬────┘
                                   │
                                   ▼
                                RETRY
                                   │
                                   ▼
                              PROCESSING
```

The exact state model will be finalized during domain modeling.

---

# 7. API Responsibility

The API should perform only operations required to accept the document.

Conceptually:

```text
POST /documents
```

performs:

```text
1. Authenticate user
2. Authorize organization access
3. Validate file
4. Store original file
5. Create document record
6. Create processing job
7. Return document information
```

It should not perform:

```text
PDF extraction
Chunking
Embedding
Vector indexing
```

inside the request lifecycle.

---

# 8. Worker Responsibility

The worker executes the ingestion pipeline.

Conceptually:

```text
Worker
 │
 ├── Load Document
 │
 ├── Extract Text
 │
 ├── Clean Text
 │
 ├── Create Chunks
 │
 ├── Generate Embeddings
 │
 ├── Index in Qdrant
 │
 └── Update Document State
```

The worker should be independently restartable.

---

# 9. Queue

Redis will initially be used as the infrastructure for background jobs.

The queue provides:

* Job buffering
* Decoupling between API and workers
* Retry mechanisms
* Work distribution
* Temporary job state

The queue should not be treated as the authoritative source of document state.

PostgreSQL remains authoritative.

---

# 10. Source of Truth

The processing state will be stored in PostgreSQL.

For example:

```text
documents
-------------------------
id
organization_id
knowledge_base_id
status
processing_attempts
error_code
error_message
created_at
updated_at
```

The queue represents work to be performed.

PostgreSQL represents the current business state.

---

# 11. Idempotency

The ingestion pipeline must be designed to tolerate retries.

A job may execute more than once because of:

* Worker crashes
* Network failures
* Queue retries
* Process restarts
* Temporary infrastructure failures

Therefore, processing must not blindly create duplicate data.

Conceptually:

```text
Document ID
     +
Processing Version
     +
Chunk ID
     │
     ▼
Deterministic Vector ID
```

The exact implementation will be defined during the document-processing design.

---

# 12. Retry Strategy

Not every error should be retried.

Errors should be classified.

### Retryable Errors

Examples:

```text
Temporary database connection failure
Temporary Qdrant failure
Temporary object-storage failure
Temporary external API failure
```

These may be retried automatically.

### Non-Retryable Errors

Examples:

```text
Unsupported file format
Corrupted document
Invalid document structure
Invalid configuration
```

These should normally transition the document to:

```text
FAILED
```

without endless retries.

---

# 13. Retry Limits

Jobs must have a maximum retry count.

Conceptually:

```text
attempt 1
   ↓
failure
   ↓
attempt 2
   ↓
failure
   ↓
attempt 3
   ↓
failure
   ↓
FAILED
```

The exact retry count and backoff strategy will be defined during implementation.

---

# 14. Exponential Backoff

Retryable jobs should use backoff rather than immediately retrying repeatedly.

Conceptually:

```text
Retry 1 → short delay
Retry 2 → longer delay
Retry 3 → longer delay
```

This prevents temporary infrastructure failures from producing request storms.

---

# 15. Dead-Letter Handling

Jobs that repeatedly fail should eventually stop retrying.

The system should retain enough information to investigate them.

Conceptually:

```text
Queue
  │
  ▼
Retry
  │
  ▼
Maximum Attempts
  │
  ▼
Failed Job / Dead-Letter State
```

The exact dead-letter implementation will depend on the selected queue technology.

---

# 16. Failure Recovery

The ingestion pipeline must account for partial failures.

Example:

```text
Extraction
   ✓

Chunking
   ✓

Embedding
   ✓

Qdrant
   ✗
```

The system must be able to retry the failed portion without corrupting the document state.

This is one reason deterministic identifiers and idempotent operations are required.

---

# 17. Document Status

The API should expose document processing status to the frontend.

For example:

```text
QUEUED
PROCESSING
READY
FAILED
```

The frontend can therefore provide useful feedback:

```text
document.pdf

Processing...
████████░░ 80%
```

The exact progress model may initially be stage-based rather than percentage-based.

---

# 18. API Response

The document upload endpoint should not wait for ingestion to finish.

Instead, it may return information similar to:

```text
HTTP 202 Accepted
```

with:

```json
{
  "document_id": "...",
  "status": "QUEUED"
}
```

The frontend can then retrieve processing status through a separate endpoint.

---

# 19. Example Workflow

```text
User
 │
 │ Upload PDF
 ▼
Frontend
 │
 │ POST /documents
 ▼
FastAPI
 │
 ├── Authenticate
 ├── Authorize
 ├── Validate
 ├── Store File
 ├── Create Document
 └── Enqueue Job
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
          └── Qdrant
                    │
                    ▼
              PostgreSQL
              status=READY
                    │
                    ▼
                 Frontend
```

---

# 20. Security Considerations

Background jobs must preserve security context.

A job should not simply trust arbitrary organization identifiers from a queue message.

The job payload should contain stable identifiers such as:

```text
document_id
```

The worker should retrieve the authoritative document and its ownership information from PostgreSQL.

Conceptually:

```text
Job
 │
 └── document_id
        │
        ▼
   PostgreSQL
        │
        ├── organization_id
        ├── knowledge_base_id
        └── storage_key
```

This prevents the queue payload from becoming an authorization source.

---

# 21. Resource Isolation

Heavy document processing should not consume all API resources.

The worker can eventually have independent:

* CPU limits
* Memory limits
* Concurrency
* Scaling rules

This protects the API from ingestion workloads.

---

# 22. Observability

Each processing job should have a traceable identifier.

Conceptually:

```text
Job ID
  │
  ├── Document
  ├── Extraction
  ├── Chunking
  ├── Embedding
  └── Vector Indexing
```

Logs should make it possible to answer:

* Which document failed?
* Which organization owns it?
* Which processing stage failed?
* Which attempt was this?
* What was the underlying error?

---

# 23. Testing

The asynchronous architecture should be tested at multiple levels.

### Unit Tests

Test individual processing components.

Examples:

```text
PDFExtractor
Chunker
EmbeddingService
```

### Integration Tests

Test:

```text
Worker
+
PostgreSQL
+
Qdrant
+
Object Storage
```

### End-to-End Tests

Test the complete workflow:

```text
Upload
  ↓
Processing
  ↓
Ready
  ↓
Retrieval
  ↓
Answer
```

---

# 24. Technology Selection

The initial queue implementation will use Redis-based background processing.

The exact Python job framework will be selected during implementation based on:

* Reliability
* Async support
* Retry support
* Monitoring
* Developer experience
* Operational simplicity

The architecture does not depend on a specific queue library.

---

# 25. Consequences

## Positive Consequences

### Responsive API

Users do not wait for the entire ingestion pipeline.

### Better Reliability

Failed jobs can be retried.

### Resource Isolation

Heavy processing does not directly consume API worker resources.

### Scalability

Additional workers can process jobs concurrently.

### Better User Experience

The UI can expose processing status.

### Future Extensibility

Additional processing stages can be introduced without changing the upload request lifecycle.

---

## Negative Consequences

### More Infrastructure

Redis and worker processes are required.

### Distributed State

The system must coordinate PostgreSQL, Redis, Qdrant, and object storage.

### Debugging Complexity

Asynchronous failures can be harder to reproduce.

### Eventual Consistency

A document may exist before its vectors are available.

---

# 26. Rejected Alternative

Synchronous document processing is rejected for production architecture.

It may still be useful for:

* Local experiments
* Unit tests
* Development utilities

But it will not be the production ingestion model.

---

# 27. Final Decision

KnowledgeHub will process documents asynchronously using:

```text
FastAPI
   │
   ▼
Redis Queue
   │
   ▼
Background Worker
   │
   ├── Extraction
   ├── Cleaning
   ├── Chunking
   ├── Embedding
   └── Qdrant Indexing
```

PostgreSQL remains the authoritative source for document state.

The processing pipeline must support:

* Retries
* Idempotency
* Failure classification
* Status tracking
* Observability

**Status: Accepted**
