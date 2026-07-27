# Data Model: RAG Testing App

## Entities

### TestConfiguration
- id: string
- name: string
- uploadedFileIds: string[]
- selectedModel: string
- selectedDatabase: string
- createdAt: datetime
- updatedAt: datetime
- status: enum (draft, ready, running, completed, failed)

### UploadedFile
- id: string
- configurationId: string
- originalName: string
- mimeType: string
- storagePath: string
- sizeBytes: number
- uploadedAt: datetime

### TestRun
- id: string
- configurationId: string
- startedAt: datetime
- completedAt: datetime|null
- status: enum (queued, running, completed, failed)
- resultSummary: string|null
- errorMessage: string|null
- metrics: object

## Relationships
- One TestConfiguration can contain many UploadedFile records.
- One TestConfiguration can have many TestRun records.

## Validation Rules
- A configuration MUST include at least one uploaded file.
- A selected model and database MUST be valid options from the backend-supported catalog.
- A run MUST capture a status transition and a result summary when completed.
