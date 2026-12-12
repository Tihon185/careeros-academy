# ADR-002: BPMN 2.0 Modeler

- Status: Proposed candidate, subject to license/design review
- Date: 2026-12-10

## Decision

Use `bpmn-js` as the first candidate for the embedded BPMN 2.0 modeler. It supports browser-based BPMN 2.0 viewing/editing and XML import/export.

## Constraint

The bpmn.io license requires the project watermark to remain visible and unchanged. It cannot be hidden behind controls or removed. If this conflicts with the product's visual requirements, select an alternative implementation and perform a fresh legal/license review before development.

## MVP acceptance

The student can build, edit, save, reopen, validate, and export a BPMN diagram within the lesson without leaving the platform.
