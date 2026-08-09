# KnowledgeHub

Production-oriented multi-tenant RAG SaaS platform.

## Status

🚧 Under active development

## Architecture

KnowledgeHub is designed as a modular monolith with:

- FastAPI backend
- PostgreSQL for primary application data
- Qdrant for vector search
- Object storage for documents
- Async document processing
- Multi-tenant architecture

## Development

Backend development uses:

- Python 3.12
- FastAPI
- Pydantic
- pytest
- Ruff

See the `docs/` directory for architecture and requirements documentation.
