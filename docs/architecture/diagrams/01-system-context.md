# C4 Level 1 — System Context

## 1. Purpose

This diagram describes KnowledgeHub from a high-level system perspective.

It identifies:

* The people who interact with KnowledgeHub
* The KnowledgeHub system itself
* External systems that KnowledgeHub depends on

Internal implementation details such as FastAPI, PostgreSQL, Redis, Qdrant, and background workers are intentionally excluded from this level.

---

# 2. System Context Diagram

```mermaid
C4Context

title KnowledgeHub — System Context

Person(user, "User", "A user who manages knowledge bases, uploads documents, and asks questions.")

Person(admin, "Organization Administrator", "An organization administrator who manages members, knowledge bases, documents, and organization settings.")

System(knowledgehub, "KnowledgeHub", "Multi-tenant SaaS platform that allows organizations to manage knowledge bases and interact with their documents using RAG-powered AI.")

System_Ext(llm, "LLM Provider", "External AI provider used to generate responses from retrieved knowledge.")

System_Ext(embedding, "Embedding Provider", "External AI service used to generate vector embeddings for documents and queries.")

System_Ext(email, "Email Provider", "External service used for transactional emails such as invitations, authentication, and notifications.")

Rel(user, knowledgehub, "Uses")
Rel(admin, knowledgehub, "Administers organization through")

Rel(knowledgehub, llm, "Generates AI responses using")
Rel(knowledgehub, embedding, "Generates embeddings using")
Rel(knowledgehub, email, "Sends transactional emails through")
```

---

# 3. Actors

## User

A regular KnowledgeHub user.

Typical activities include:

* Signing in
* Viewing accessible organizations
* Accessing knowledge bases
* Uploading documents
* Viewing document processing status
* Asking questions
* Viewing conversations
* Reviewing retrieved citations

The user can only access resources allowed by their organization membership and permissions.

---

## Organization Administrator

An organization administrator has additional permissions.

Typical activities include:

* Managing organization members
* Inviting users
* Managing roles
* Creating knowledge bases
* Managing documents
* Managing organization-level settings
* Monitoring document processing

The administrator is still subject to tenant isolation and authorization rules.

---

# 4. KnowledgeHub

KnowledgeHub is the system under development.

It provides:

* Authentication
* Multi-tenancy
* Organization management
* Membership and authorization
* Knowledge base management
* Document ingestion
* Document processing
* Semantic retrieval
* RAG-powered conversations
* Citations
* Auditability

The internal architecture is intentionally hidden from this diagram.

At this level, KnowledgeHub is treated as a single system.

---

# 5. External Systems

## LLM Provider

KnowledgeHub uses an external Large Language Model provider to generate responses.

The provider receives the relevant context selected by the RAG pipeline and generates the final answer.

Conceptually:

```text
User Question
      │
      ▼
KnowledgeHub
      │
      ├── Retrieve relevant knowledge
      │
      ▼
   LLM Provider
      │
      ▼
Generated Answer
```

The application should not expose provider-specific details to the rest of the domain unnecessarily.

---

## Embedding Provider

KnowledgeHub uses an embedding model/provider to transform text into vector representations.

Embeddings are required during:

### Document ingestion

```text
Document
   ↓
Chunks
   ↓
Embeddings
```

### Query processing

```text
User Question
   ↓
Query Embedding
   ↓
Vector Retrieval
```

The embedding provider may eventually be:

* A hosted API
* A self-hosted model
* A locally deployed embedding service

The architecture should therefore keep the embedding implementation behind an internal abstraction.

---

## Email Provider

KnowledgeHub may use an external email provider for transactional communication.

Examples include:

* Organization invitations
* Email verification
* Password reset
* Security notifications
* Other system notifications

The specific provider will be selected later.

---

# 6. Primary Relationships

## User → KnowledgeHub

```text
User
  │
  │ Uses
  ▼
KnowledgeHub
```

The user interacts with KnowledgeHub through the web application.

---

## Organization Administrator → KnowledgeHub

```text
Organization Administrator
            │
            │ Administers
            ▼
       KnowledgeHub
```

Administrative capabilities are determined by the user's organization membership and role.

---

## KnowledgeHub → LLM Provider

```text
KnowledgeHub
     │
     │ Generates responses using
     ▼
LLM Provider
```

KnowledgeHub controls what context is sent to the LLM.

The external LLM provider is not responsible for tenant authorization.

---

## KnowledgeHub → Embedding Provider

```text
KnowledgeHub
     │
     │ Generates embeddings using
     ▼
Embedding Provider
```

Embedding generation is part of the RAG ingestion and retrieval workflows.

---

## KnowledgeHub → Email Provider

```text
KnowledgeHub
     │
     │ Sends transactional emails through
     ▼
Email Provider
```

---

# 7. Security Boundary

The main security boundary is between:

```text
External Users
      │
      ▼
┌──────────────────────┐
│     KnowledgeHub     │
│                      │
│ Authentication       │
│ Authorization        │
│ Tenant Isolation     │
└──────────────────────┘
```

External AI and email providers are also outside the KnowledgeHub trust boundary.

Sensitive information sent to external providers must be deliberately controlled.

For example, the RAG system must not send unrelated tenant data to the LLM provider.

---

# 8. Important Architectural Principle

At the System Context level, we intentionally do **not** show:

```text
PostgreSQL
Redis
Qdrant
MinIO
FastAPI
React / Next.js
Workers
```

Those are implementation details of KnowledgeHub and belong primarily to the next C4 level:

> **C4 Level 2 — Container Diagram**

The purpose of this diagram is to answer:

> **Who interacts with KnowledgeHub, and what external systems does KnowledgeHub interact with?**

It should remain understandable to a technical or non-technical stakeholder without requiring knowledge of the implementation.

---

# 9. Current System Boundary

```text
┌───────────────────────────────────────────────────────────┐
│                                                           │
│                     KnowledgeHub                          │
│                                                           │
│  Multi-tenant RAG SaaS platform                          │
│                                                           │
└───────────────────────────────────────────────────────────┘
       ▲                  ▲                    │
       │                  │                    │
       │                  │                    │
     User              Admin                  │
                                            │
                         ┌──────────────────┼──────────────────┐
                         │                  │                  │
                         ▼                  ▼                  ▼
                     LLM Provider    Embedding Provider   Email Provider
```

---

# 10. Future Evolution

The exact external providers are intentionally not hard-coded into the architecture yet.

For example:

```text
LLM Provider
     │
     ├── Provider A
     ├── Provider B
     └── Self-hosted Model
```

Similarly:

```text
Embedding Provider
     │
     ├── Hosted Embeddings
     └── Self-hosted Embedding Model
```

This allows the application to change infrastructure providers without changing the high-level domain architecture.

---

# 11. Decision

The KnowledgeHub System Context consists of:

### People

* User
* Organization Administrator

### System

* KnowledgeHub

### External Systems

* LLM Provider
* Embedding Provider
* Email Provider

Internal infrastructure will be documented in the C4 Container Diagram.
