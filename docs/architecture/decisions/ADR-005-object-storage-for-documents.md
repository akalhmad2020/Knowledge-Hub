# ADR-005 — Object Storage for Documents

**Status:** Accepted
**Date:** 2026-08-08
**Decision Type:** Architecture / Storage

---

# 1. Context

KnowledgeHub allows users to upload documents such as:

* PDF files
* Text documents
* Other supported document formats

The original files must be persisted independently from application metadata and vector representations.

The architecture currently contains three primary persistence responsibilities:

```text
PostgreSQL
    → Application state

Qdrant
    → Vector representations

Object Storage
    → Original files
```

We need a storage solution for the original uploaded documents.

---

# 2. Problem

We need to determine where uploaded files should be stored.

Possible approaches include:

1. PostgreSQL
2. Local filesystem
3. Object storage

The solution must support:

* Large files
* Secure access
* Scalability
* Metadata separation
* Backup and recovery
* Production deployment
* Future migration between cloud providers

---

# 3. Options Considered

## Option A — Store Files in PostgreSQL

Files could be stored using binary database fields.

Conceptually:

```text
documents
    │
    └── file_data BYTEA
```

### Advantages

* Single database
* Transactional consistency
* Simple conceptual model

### Disadvantages

* Database size grows rapidly
* Database backups become larger
* Database performance can be affected
* File delivery is not the primary responsibility of PostgreSQL
* Storage costs can increase
* Large binary objects complicate database operations

This approach is rejected.

---

# 4. Option B — Local Filesystem

Files could be stored directly on the application server.

Example:

```text
/app/uploads/
    document-1.pdf
    document-2.pdf
```

### Advantages

* Very simple
* Easy local development
* No additional service required

### Disadvantages

* Files are tied to a specific server
* Difficult to scale horizontally
* Containers are ephemeral
* Backup management becomes more complicated
* Replacing servers can cause data loss
* Multiple application instances require shared storage

This approach is rejected for production.

It may still be useful for temporary local development.

---

# 5. Option C — Object Storage

Object storage stores files as independent objects.

Examples include:

* Amazon S3
* Cloudflare R2
* Google Cloud Storage
* Azure Blob Storage
* MinIO

The application interacts with storage using an object-storage API.

Conceptually:

```text id="s7nxri"
Application
     │
     ▼
Object Storage
     │
     ├── document-a.pdf
     ├── document-b.pdf
     └── document-c.pdf
```

### Advantages

* Designed for files and binary objects
* Highly scalable
* Independent from application servers
* Works well with containers
* Supports secure access patterns
* Supports lifecycle policies
* Compatible with cloud storage providers
* Easier backup and replication strategies

### Disadvantages

* Additional infrastructure
* Requires storage credentials
* Requires explicit access-control design
* Separate consistency concerns

---

# 6. Decision

We will use:

> **S3-compatible Object Storage for original documents.**

The application will not depend directly on a specific cloud provider.

For local development, we will use:

> **MinIO**

For production, the same storage abstraction can target an S3-compatible provider such as:

* Amazon S3
* Cloudflare R2
* Other compatible object-storage providers

The application should interact through an internal storage abstraction rather than directly coupling business logic to a specific provider.

---

# 7. Storage Architecture

The resulting architecture is:

```text id="byw2ur"
                    KnowledgeHub
                         │
             ┌───────────┼───────────┐
             │           │           │
             ▼           ▼           ▼
        PostgreSQL     Qdrant    Object Storage
        Metadata       Vectors      Documents
```

The responsibilities are intentionally separated.

---

# 8. PostgreSQL vs Object Storage

PostgreSQL stores document metadata:

```text id="byk0ku"
documents
-------------------------
id
organization_id
knowledge_base_id
filename
content_type
size
storage_key
status
created_at
updated_at
deleted_at
```

Object storage stores the actual file:

```text id="knh90j"
organizations/{organization_id}/
knowledge-bases/{knowledge_base_id}/
documents/{document_id}/original.pdf
```

PostgreSQL therefore knows **what the document is**, while object storage contains **the document itself**.

---

# 9. Storage Key Design

Files should not be stored using the original filename as the primary storage identifier.

Instead, the system should generate deterministic or unique storage keys.

Example:

```text id="d9j8q0"
organizations/
    {organization_id}/
        knowledge-bases/
            {knowledge_base_id}/
                documents/
                    {document_id}/
                        original.pdf
```

This provides:

* Tenant separation
* Predictable organization
* Unique document paths
* Reduced filename collision risk

The original filename remains metadata in PostgreSQL.

---

# 10. Security

The original files must not be publicly accessible.

The application should control access.

The preferred access pattern is:

```text id="xk3q3k"
User
 │
 ▼
FastAPI
 │
 ├── Authenticate
 ├── Authorize
 │
 ▼
Generate controlled access
 │
 ▼
Object Storage
```

The client should not be allowed to freely access arbitrary object keys.

---

# 11. Private Buckets

Document storage will use private buckets.

Conceptually:

```text id="b2h8pa"
knowledgehub-documents
    │
    ├── private
    ├── no public listing
    └── no anonymous reads
```

Public access will not be required.

---

# 12. Access Patterns

Two primary access patterns are expected.

## Upload

```text id="hdbm7x"
Client
   │
   ▼
API
   │
   ▼
Object Storage
```

The API validates the upload before allowing it to be persisted.

---

## Download

```text id="z7o3cs"
Client
   │
   ▼
API
   │
   ├── Authenticate
   ├── Authorize
   │
   ▼
Controlled Object Access
```

Depending on the final implementation, the API may:

1. Stream the file
2. Generate a short-lived signed URL

The exact mechanism will be finalized during API/security design.

---

# 13. Upload Security

The application must not trust the client-provided filename or content type.

Validation should consider:

* File extension
* MIME type
* File size
* Actual file structure
* Supported document formats

For example:

```text id="2qmtm8"
filename.pdf
```

does not automatically mean that the content is a valid PDF.

File validation belongs to the ingestion boundary.

---

# 14. File Size Limits

The system will enforce configurable maximum upload sizes.

Example configuration:

```text id="j80sqf"
MAX_UPLOAD_SIZE
```

The value will be configurable per environment.

The exact production limit will be defined during requirements and security implementation.

---

# 15. Object Storage Lifecycle

Document lifecycle should be coordinated with application lifecycle.

For example:

```text id="8d4n2n"
Document Created
      │
      ▼
Object Stored
      │
      ▼
Document Processed
      │
      ▼
Document Available
```

If a document is soft-deleted, the original object should not necessarily be immediately physically deleted.

This is consistent with the project's soft-delete strategy.

---

# 16. Soft Delete

Knowledge Bases and documents may use soft deletion.

Therefore:

```text id="t9az8m"
deleted_at IS NOT NULL
```

does not immediately imply:

```text id="b0b9q6"
DELETE object from storage
```

Physical deletion may happen later through a controlled cleanup process.

This provides:

* Recovery opportunities
* Protection against accidental deletion
* Easier auditability
* Controlled cleanup

---

# 17. Garbage Collection

Objects that are no longer referenced by active application records may eventually be cleaned up.

A future cleanup worker may perform:

```text id="y7j6b2"
Find orphaned objects
       │
       ▼
Verify no active reference
       │
       ▼
Apply retention policy
       │
       ▼
Delete object
```

Physical deletion must be conservative.

The cleanup system must never delete an object merely because it is temporarily unavailable in PostgreSQL.

---

# 18. Object Storage and Document Processing

The asynchronous worker will retrieve documents from object storage.

Conceptually:

```text id="0fsl2n"
Worker
  │
  ▼
PostgreSQL
  │
  └── storage_key
         │
         ▼
Object Storage
         │
         ▼
Original File
         │
         ▼
Text Extraction
```

The worker should use the storage abstraction rather than directly constructing provider-specific URLs.

---

# 19. Storage Abstraction

The application will introduce an internal abstraction.

Conceptually:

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

The business logic should depend on this abstraction rather than MinIO or AWS-specific APIs.

This allows:

```text id="n4oc9h"
Application
     │
     ▼
ObjectStorage Interface
     │
     ├── MinIO
     ├── Amazon S3
     └── Other S3-compatible provider
```

---

# 20. Local Development

Local development will use MinIO through Docker Compose.

Conceptually:

```text id="u5y7fy"
Docker Compose

├── PostgreSQL
├── Redis
├── Qdrant
└── MinIO
```

This gives developers a production-like storage interface without requiring a cloud account.

---

# 21. Production

Production may use a managed object-storage service.

The application configuration should therefore use environment-based configuration such as:

```text id="4p5u3h"
STORAGE_ENDPOINT
STORAGE_ACCESS_KEY
STORAGE_SECRET_KEY
STORAGE_BUCKET
STORAGE_REGION
```

Secrets must never be committed to Git.

---

# 22. Backup and Recovery

Original documents are critical application data.

The production storage strategy must therefore consider:

* Versioning where appropriate
* Replication
* Backup policies
* Retention
* Recovery testing

The exact production configuration depends on the selected provider.

---

# 23. Observability

Storage operations should produce structured logs containing safe identifiers such as:

```text id="m7ak1s"
document_id
organization_id
operation
duration
result
```

Sensitive credentials and signed URLs must never be logged.

---

# 24. Consequences

## Positive Consequences

### Scalable File Storage

Large document collections can grow independently from PostgreSQL.

### Better Database Performance

Large binary files do not consume PostgreSQL storage and database resources.

### Container-Friendly

Files are not tied to application containers.

### Provider Flexibility

The application can move between S3-compatible providers.

### Better Security Model

Private object storage can be combined with application-level authorization and short-lived access.

---

## Negative Consequences

### Additional Infrastructure

Object storage becomes another production dependency.

### Access-Control Complexity

File access must be explicitly secured.

### Distributed Data

Metadata and file contents exist in different systems.

### Lifecycle Management

Deletion, retention, and orphan cleanup must be designed carefully.

---

# 25. Rejected Alternatives

## PostgreSQL

Rejected as the primary storage location for original binary documents because it couples large file storage with transactional application data.

## Local Filesystem

Rejected for production because it is not suitable for horizontally scaled and containerized deployments.

---

# 26. Decision Summary

| Requirement          | PostgreSQL |  Local FS | Object Storage |
| -------------------- | ---------: | --------: | -------------: |
| Large files          |       Good |      Good |      Excellent |
| Scalability          |     Medium |       Low |      Excellent |
| Container-friendly   |     Medium |      Poor |      Excellent |
| Database isolation   |       Poor | Excellent |      Excellent |
| Cloud deployment     |       Good |      Poor |      Excellent |
| Access control       |  Excellent |    Medium |      Excellent |
| Provider portability |        N/A |       N/A |      Excellent |
| KnowledgeHub fit     |       Poor |      Poor |   **Selected** |

---

# 27. Final Decision

KnowledgeHub will use **S3-compatible Object Storage** for original uploaded documents.

The initial local development environment will use **MinIO**.

The application will communicate through an internal storage abstraction.

The final persistence architecture is:

```text
PostgreSQL
    │
    └── Application metadata/state

Qdrant
    │
    └── Embeddings/vector retrieval

Object Storage
    │
    └── Original documents
```

All uploaded documents will remain private by default.

**Status: Accepted**
