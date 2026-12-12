# ADR-003: Embedded SQL Playground

- Status: Proposed candidate, subject to technical spike
- Date: 2026-12-10

## Decision

Use PGlite as the first candidate for the in-browser SQL practice runtime. It provides PostgreSQL in WebAssembly and supports browser persistence through IndexedDB.

## Boundaries

- The playground uses a separate exercise database and seeded dataset.
- It never connects to production Supabase PostgreSQL.
- The LMS stores learner progress, query attempts and completion metadata separately.
- The exercise runtime supports reset, query/result display, time/row limits and a defined subset of SQL statements.
- The MVP is an educational practice tool, not a proctored certification environment.

## Validation

Run a technical spike on current Chrome, Firefox and Safari targets; measure cold-start download, memory, query responsiveness, persistence and reset behavior before committing to the library.
