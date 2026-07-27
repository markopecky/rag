---

description: "Task list template for feature implementation"
---

# Tasks: RAG Testing App

**Input**: Design documents from `/specs/001-rag-testing-app/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: The examples below include test tasks because the feature specification requests automated validation.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create the backend service entry points for test configuration and run orchestration in src/api/routes/
- [x] T002 Create the initial mobile app shell structure for iOS and Android in src/mobile/
- [x] T003 [P] Add backend dependency and configuration scaffolding for file upload, run status, and result persistence

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before any user story can be implemented

- [x] T004 Create shared models for test configurations, uploaded files, and test runs in src/models/test_models.py
- [x] T005 Implement a configuration service for validating selected files, model, and database inputs in src/services/test_config_service.py
- [x] T006 Implement a run orchestration service that can start and monitor RAG test execution in src/services/test_run_service.py
- [x] T007 Implement a RAG execution bridge that reuses the existing ingestion and retrieval pipeline in src/services/rag_runner_service.py
- [x] T008 Create persistence and state handling for run progress and result summaries

---

## Phase 3: User Story 1 - Upload and configure a test run (Priority: P1) 🎯 MVP

**Goal**: Let users create a test configuration from the mobile app by uploading files and choosing model and database options.

**Independent Test**: A user can create a new configuration, upload supported files, and start a test run from the app.

### Tests for User Story 1

- [x] T009 [P] [US1] Add backend contract tests for configuration submission and run creation in tests/unit/test_test_run_api.py
- [x] T010 [P] [US1] Add integration tests for the upload-to-run workflow in tests/integration/test_rag_test_flow.py

### Implementation for User Story 1

- [x] T011 [P] [US1] Create the upload and configuration UI flow in src/mobile/app_shell/screens/configuration_screen.py
- [x] T012 [US1] Implement file selection and validation handling in src/mobile/app_shell/services/file_selection_service.py
- [x] T013 [US1] Implement model and database picker state and submission logic in src/mobile/app_shell/services/configuration_service.py
- [x] T014 [US1] Connect the mobile configuration flow to the backend test-run API in src/api/routes/test_runs.py
- [x] T015 [US1] Add error handling and user guidance for unsupported files and invalid selections

**Checkpoint**: At this point, User Story 1 should be fully functional and testable independently.

---

## Phase 4: User Story 2 - Review test results (Priority: P2)

**Goal**: Show clear results after a run completes so users can see what happened and whether the configuration succeeded.

**Independent Test**: A user can start a run and review the completed result summary in the app.

### Tests for User Story 2

- [x] T016 [P] [US2] Add result rendering tests for success and failure states in tests/unit/test_results_view.py

### Implementation for User Story 2

- [x] T017 [P] [US2] Create the results screen UI in src/mobile/app_shell/screens/results_screen.py
- [x] T018 [US2] Implement result polling and status refresh handling in src/mobile/app_shell/services/results_service.py
- [x] T019 [US2] Expose run status and result summaries through the backend response contract in src/api/routes/test_runs.py
- [x] T020 [US2] Add progress and error messaging for interrupted or failed runs

**Checkpoint**: At this point, User Story 2 should be independently functional for completed and failed runs.

---

## Phase 5: User Story 3 - Manage repeated test runs (Priority: P3)

**Goal**: Let users save and revisit configurations and rerun prior test scenarios.

**Independent Test**: A user can reopen a previous configuration and launch a new matching run.

### Tests for User Story 3

- [x] T021 [P] [US3] Add tests for configuration reuse and history retrieval in tests/integration/test_configuration_history.py

### Implementation for User Story 3

- [x] T022 [P] [US3] Implement configuration save and history storage in src/services/test_config_service.py
- [x] T023 [US3] Create a history/listing screen in src/mobile/app_shell/screens/history_screen.py
- [x] T024 [US3] Connect history selection to rerun the saved configuration from the app

**Checkpoint**: At this point, User Stories 1, 2, and 3 should all be independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [x] T025 [P] Documentation updates for backend endpoints and mobile flows in readme.md and specs/001-rag-testing-app/quickstart.md
- [x] T026 Refactor shared mobile and backend logic for maintainability and consistency
- [x] T027 Performance optimization for uploads, polling intervals, and result rendering
- [x] T028 [P] Add or update regression tests for impacted RAG workflows in tests/unit/ and tests/integration/
- [x] T029 Verify consistent user-facing messaging and interaction patterns across iOS and Android
- [x] T030 Run the quickstart validation flow and capture any gaps

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P2)**: Can start after Foundational (Phase 2) - May rely on US1 outputs but should remain independently testable
- **User Story 3 (P3)**: Can start after Foundational (Phase 2) - May reuse US1 capabilities but should remain independently testable

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel
- All Foundational tasks marked [P] can run in parallel within Phase 2
- User Story 1 tasks marked [P] can run in parallel
- User Story 2 and 3 tasks marked [P] can run in parallel where dependencies allow

---

## Parallel Example: User Story 1

```bash
Task: "Add backend contract tests for configuration submission and run creation"
Task: "Add integration tests for the upload-to-run workflow"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test the upload, configuration, and run start flow independently
5. Deploy/demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Deploy/Demo (MVP!)
3. Add User Story 2 → Test independently → Deploy/Demo
4. Add User Story 3 → Test independently → Deploy/Demo
5. Each story adds value without breaking previous stories
