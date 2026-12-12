# ADR-001: Platform Core, Learning Engine and Course Content Packages

- Status: Proposed
- Date: 2026-12-10

## Context

CareerOS must first support one owner and an invited student but later scale to a school with multiple students, instructors and course authors. Courses should be changeable and addable without changing platform code for ordinary content changes.

## Decision

Separate the system into five boundaries:

1. Platform Core — identity, organizations, memberships, invitations, access, enrollments, learner state, XP and audit.
2. Learning Engine — course player, block registry, assessment orchestration, mastery and completion.
3. Practice Tool Adapters — BPMN, SQL, API, later UML tools.
4. Course Content Packages — declarative, versioned content data.
5. Content Operations — import, validate, preview, publish and rollback.

Published content is immutable. A change creates a new content/course version. Existing student attempts remain pinned to the version used when the work was performed.

## Consequences

- Adding a new course with already-supported blocks does not require application deployment.
- Adding a new block type requires a new renderer/validator adapter, schema and tests.
- Course packages cannot execute arbitrary JavaScript or backend code.
- A lightweight package import workflow is in MVP; a visual WYSIWYG course authoring CMS is proposed for Phase 2.
