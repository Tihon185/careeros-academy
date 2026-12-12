# ADR-004: Course authoring workflow in MVP

- Status: Proposed — requires Product Owner confirmation
- Date: 2026-12-10

## Decision

The MVP will support a structured Course Package workflow: Import → Validate → Preview → Publish. Course packages are authored as structured files in a private content repository and uploaded through the Owner Panel.

A full visual drag-and-drop course builder is deferred until the block model and content authoring requirements are stable.

## Rationale

This gives strong separation of course data and application logic without the cost and complexity of building an LMS-grade CMS before the learning runtime is proven.

## Open confirmation

Confirm whether editing individual content blocks inside the Owner Panel is required in the first public pilot, or package-file editing is acceptable for the first iteration.
