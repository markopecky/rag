# Research: RAG Testing App

## Decision: Use a lightweight mobile-friendly orchestration API

**Rationale**: The existing repository already contains the backend RAG pipeline, so the mobile app should call a backend service rather than reimplementing ingestion, retrieval, and generation logic. This keeps the architecture aligned with the current codebase and makes testing easier.

**Alternatives considered**:
- Building the app entirely inside the existing Python web service: rejected because the request explicitly calls for a native mobile experience.
- Embedding the full RAG engine directly in the mobile client: rejected because it would duplicate server-side logic and increase maintenance cost.

## Decision: Support a curated set of common document formats first

**Rationale**: The spec requests a variety of files from the front-end perspective, but the current repository already has support for text, PDF, Word, and image documents. The first version should target those formats with clear validation messages for unsupported files.

**Alternatives considered**:
- Supporting every possible file type immediately: rejected because it would increase complexity and validation burden without proving the core workflow.

## Decision: Use configurable model and database selection through explicit backend settings

**Rationale**: The existing configuration already points to model names and vector store settings. The app should expose these as user-selectable options, while keeping defaults and validation on the backend so the mobile front end remains simple.

**Alternatives considered**:
- Letting the app hard-code models and databases: rejected because it would prevent flexible testing and violate the requirement for user choice.
