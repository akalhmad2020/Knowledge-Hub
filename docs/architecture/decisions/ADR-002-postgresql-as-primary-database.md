# ADR-002 — PostgreSQL as Primary Database


**Decision Type:** Data Architecture

---

# 1. Context

KnowledgeHub is a multi-tenant SaaS application with several types of persistent data:

* Users
* Organizations
* Memberships
* Roles
* Knowledge Bases
* Documents
* Document processing state
* Conversations
* Messages
* Citations
* Audit information

These entities have strong relationships and business constraints.

For example:

```text
Organization
    │
    ├── Memberships
    │       └── Users
    │
    └── Knowledge Bases
            │
            └── Documents
                    │
                    └── Chunks
```

The system also requires:

* Strong tenant isolation
* Referential integrity
* Transactions
* Constraints
* Pagination
* Filtering
* Soft deletion
* Auditing
* Database migrations
* Reliable querying
* Future reporting and analytics

At the same time, vector search is a specialized requirement and will be handled separately by Qdrant.

---

# 2. Problem

We need to select the primary database responsible for authoritative application state.

The main candidates considered are:

1. PostgreSQL
2. MongoDB

The selected database must support the current application requirements without creating unnecessary complexity.

---

# 3. Options Considered

## Option A — PostgreSQL

PostgreSQL is a relational database supporting:

* ACID transactions
* Foreign keys
* Constraints
* Indexes
* Complex queries
* JSON/JSONB
* Full-text search
* Extensions
* Mature migration tooling

---

## Option B — MongoDB

MongoDB is a document-oriented database that provides:

* Flexible document schemas
* Document-oriented modeling
* Horizontal scalability
* Embedded documents
* Flexible data structures

MongoDB is a valid technology for many application architectures.

However, the current KnowledgeHub domain contains many relationships and consistency requirements.

---

# 4. Decision

We will use:

> **PostgreSQL as the primary system-of-record database.**

PostgreSQL will store authoritative relational application state.

Qdrant will be responsible for vector search.

Object storage will be responsible for original document files.

The resulting data architecture is:

```text
                    KnowledgeHub
                         │
             ┌───────────┼────────────┐
             │           │            │
             ▼           ▼            ▼
        PostgreSQL     Qdrant    Object Storage
        Relational     Vectors       Files
         State
```

---

# 5. Why PostgreSQL?

## 5.1 Strong Relationships

KnowledgeHub contains relationships such as:

```text
User
  │
  ▼
Membership
  │
  ▼
Organization
  │
  ▼
Knowledge Base
  │
  ▼
Document
```

These relationships are naturally represented using relational models.

PostgreSQL allows us to enforce relationships using foreign keys and constraints.

---

## 5.2 Transactions

Several operations require multiple changes to occur consistently.

For example, creating an organization may involve:

```text
Create Organization
        +
Create Owner Membership
```

A transaction can ensure that the operation either succeeds completely or is rolled back.

---

## 5.3 Tenant Isolation

Multi-tenancy is a critical security requirement.

Organization ownership can be represented explicitly:

```text
knowledge_bases
----------------
id
organization_id
name
created_at
updated_at
deleted_at
```

This allows queries to enforce organization scope consistently.

Example:

```text
WHERE organization_id = :current_organization_id
```

---

## 5.4 Data Integrity

The system can enforce constraints such as:

* Required fields
* Unique values
* Foreign keys
* Valid relationships
* Check constraints

This reduces the possibility of invalid persistent state.

---

## 5.5 Complex Queries

As the application grows, we will likely need queries such as:

```text
Organizations
    → Members
    → Knowledge Bases
    → Documents
    → Processing Status
```

Relational databases are well suited for this type of querying.

---

## 5.6 Soft Delete

The project explicitly requires soft deletion for Knowledge Bases.

A relational schema can represent this cleanly:

```text
deleted_at TIMESTAMP NULL
```

Normal queries can then filter:

```text
deleted_at IS NULL
```

---

## 5.7 Auditing

Audit information can be modeled relationally.

For example:

```text
audit_logs
-----------
id
organization_id
user_id
action
resource_type
resource_id
created_at
metadata
```

This provides a structured foundation for future auditing requirements.

---

# 6. Why Not MongoDB?

MongoDB is not being rejected because it is an inferior database.

The decision is based on the current domain requirements.

MongoDB would be attractive if KnowledgeHub primarily consisted of:

* Highly variable document structures
* Frequently changing schemas
* Data naturally represented as independent documents
* Heavy use of embedded document structures

However, the core KnowledgeHub data model is highly relational.

For example:

```text
Users
   ↕
Memberships
   ↕
Organizations
   ↕
Knowledge Bases
   ↕
Documents
   ↕
Conversations
```

Maintaining these relationships and integrity constraints is central to the application.

Therefore PostgreSQL provides a more natural foundation.

---

# 7. Why Not Store Vectors in PostgreSQL?

PostgreSQL can support vector workloads through extensions such as pgvector.

However, the project will initially use Qdrant as a dedicated vector database.

The responsibilities are intentionally separated:

```text
PostgreSQL
    ↓
Application State

Qdrant
    ↓
Vector Retrieval

Object Storage
    ↓
Original Files
```

This allows each system to focus on its primary responsibility.

---

# 8. Data Ownership

The following ownership model is established:

| Data               | System of Record               |
| ------------------ | ------------------------------ |
| Users              | PostgreSQL                     |
| Organizations      | PostgreSQL                     |
| Memberships        | PostgreSQL                     |
| Knowledge Bases    | PostgreSQL                     |
| Documents metadata | PostgreSQL                     |
| Conversations      | PostgreSQL                     |
| Messages           | PostgreSQL                     |
| Audit logs         | PostgreSQL                     |
| Original PDF files | Object Storage                 |
| Embeddings         | Qdrant                         |
| Vector metadata    | Qdrant + PostgreSQL references |

PostgreSQL remains authoritative for business state.

---

# 9. PostgreSQL and Qdrant Consistency

Qdrant and PostgreSQL are separate systems.

Therefore, the architecture must not assume that a transaction can atomically update both databases.

Document ingestion will use an explicit workflow.

Conceptually:

```text
PostgreSQL
    │
    ▼
Document = PROCESSING
    │
    ▼
Generate Chunks
    │
    ▼
Generate Embeddings
    │
    ▼
Write to Qdrant
    │
    ▼
Successful?
   / \
 Yes  No
 │     │
 ▼     ▼
READY  FAILED
```

Failure handling and idempotency will be addressed by the document-processing architecture.

---

# 10. Database Migrations

All schema changes shall be managed through version-controlled migrations.

Database schema changes must not rely on manually modifying production databases.

The project will use a migration system compatible with PostgreSQL and the selected Python ORM/database layer.

The exact ORM and migration tooling will be decided separately.

---

# 11. Indexing Strategy

Indexes will be introduced based on actual query patterns.

Likely indexed fields include:

```text
users.email

memberships.user_id
memberships.organization_id

knowledge_bases.organization_id
knowledge_bases.deleted_at

documents.knowledge_base_id
documents.status

conversations.organization_id
conversations.user_id
```

Indexes will be reviewed as the application evolves.

---

# 12. Consequences

## Positive Consequences

### Strong Data Integrity

Relationships and constraints can be enforced by the database.

### Transaction Support

Critical operations can use ACID transactions.

### Good Fit for SaaS Data

Organizations, users, memberships, permissions, and resources map naturally to relational structures.

### Mature Ecosystem

PostgreSQL has mature tooling for:

* Backups
* Monitoring
* Migrations
* Replication
* Performance analysis

### Future Flexibility

PostgreSQL can also support semi-structured data through JSONB when appropriate.

---

## Negative Consequences

### Schema Management

Changes to relational structures require migrations.

### More Explicit Modeling

Relationships need to be modeled deliberately.

### Additional Vector Database

The architecture still requires Qdrant for vector retrieval.

### Database Expertise

The team must understand:

* Indexing
* Transactions
* Query optimization
* Connection management
* Migrations

---

# 13. Rejected Alternative

MongoDB is not selected as the primary database.

This decision does not prevent the project from using MongoDB in a future subsystem if a specific requirement makes it appropriate.

The decision is specifically:

> PostgreSQL is the authoritative relational system of record for the current KnowledgeHub architecture.

---

# 14. Future Re-evaluation

This decision may be revisited if requirements change significantly.

Potential reasons include:

* A fundamentally document-oriented domain
* New workloads requiring a different persistence model
* Significant scaling requirements
* New infrastructure constraints

Such a change would require a new ADR rather than silently replacing the database.

---

# 15. Decision Summary

| Requirement           | PostgreSQL                 |
| --------------------- | -------------------------- |
| Relational data       | Excellent                  |
| Transactions          | Excellent                  |
| Referential integrity | Excellent                  |
| Multi-tenancy         | Excellent                  |
| Complex queries       | Excellent                  |
| Soft deletion         | Excellent                  |
| Auditing              | Excellent                  |
| JSON data             | Supported                  |
| Vector search         | Possible, but not selected |
| KnowledgeHub fit      | **Excellent**              |

---

# 16. Final Decision

**PostgreSQL is the primary system-of-record database for KnowledgeHub.**

The architecture will use:

```text
PostgreSQL
    → Application state

Qdrant
    → Vector search

Object Storage
    → Original documents
```

**Status: Accepted**
