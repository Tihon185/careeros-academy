# CareerOS Academy — Course Package Specification v1.0

**Status:** Proposed technical contract for MVP  
**Related document:** CareerOS Academy SRS v0.3  
**Purpose:** Keep the platform runtime independent from course-specific content so courses can be authored, replaced, versioned, previewed, and published without changing the platform code.

## 1. Core principle

The platform is a reusable learning runtime. A course is data, not a branch of application code.

- **Platform Core** owns identity, organizations, memberships, invitations, enrollment, permissions, progress, notes, submissions, XP ledger, audit events, and user settings.
- **Learning Engine** renders registered learning blocks and manages navigation, prerequisites, checkpoints, assessment orchestration, scoring, mastery, and completion rules.
- **Practice Tool Adapters** provide specialized interactive runtimes such as BPMN Modeler, SQL Playground, and later UML/API labs.
- **Course Content Packages** define course metadata, outcomes, modules, lessons, block payloads, datasets, examples, rubrics, and references to private assessment/grader definitions.
- **Content Operations** validates, previews, imports, versions, publishes, and rolls back package releases.

Adding a new course that uses already-supported block types must not require a frontend/backend code change or application deployment. Adding a genuinely new interactive block type requires a new renderer/adapter and its tests; existing courses must continue to render unchanged.

## 2. Package directory layout

```text
course-package/
  manifest.json
  lessons/
    RE-01-01.json
    RE-01-02.json
  assets/
    diagrams/
    images/
    datasets/
  private/
    assessments/
    graders/
  README.md
```

The `private/` area is imported into protected storage/tables and is never returned to a student client. A package is immutable after publication. A correction produces a new `package_version` and a new published `course_version`.

## 3. Manifest contract

The manifest is the package entry point. It defines:

- `schema_version`: contract version understood by the Learning Engine.
- `package_id`: stable package identifier.
- `package_version`: semantic version of this content release.
- `course`: stable course identity and learner-facing metadata.
- `compatibility`: minimum/maximum supported Learning Engine versions and required block types.
- `modules`: ordered module/lesson references.
- `assets`: package assets with media type and path.
- `private_resources`: protected assessment/grader resource references.

Do not put application secrets, arbitrary scripts, database credentials, or executable HTML/JavaScript in a course package.

## 4. Lesson contract

Each lesson file contains:

- stable `lesson_id`, title, sequence, estimated minutes;
- explicit learning outcomes and prerequisites;
- ordered `blocks`;
- optional recap/glossary references.

Each block has a stable `id`, a registered `type`, a `type_version`, and a type-specific declarative `payload`. The block registry owns rendering and validation. Course packages only provide the data consumed by the renderer.

## 5. MVP block registry

| Block type | Purpose | Typical payload |
|---|---|---|
| `rich_text` | Structured theory | Markdown/rich-text document, headings, lists |
| `heading` | Section navigation / divider | eyebrow, text/title |
| `accordion` | Expandable deep-dive sections | items with id, title and body |
| `tabs` | Side-by-side conceptual comparison | tabs with id, label and body |
| `callout` | Key rule, caution, takeaway | tone, title, body |
| `worked_example` | Step-by-step example | context, input, steps, result, explanation |
| `diagram` | Static learning diagram | asset reference, caption, alt text |
| `code_sample` | Explain a code/SQL fragment | language, source, annotations |
| `single_choice` | One correct option | prompt, options, feedback reference |
| `multi_select` | Several correct options | prompt, options, feedback reference |
| `true_false` | Evaluate a claim | statement, feedback reference |
| `matching` | Match terms or concepts | left/right items, match assessment reference |
| `ordering` | Put steps in order | items, expected-order assessment reference |
| `bpmn_lab` | Visual BPMN exercise | task brief, starter XML, palette profile, validator reference, rubric reference |
| `sql_lab` | SQL exercise | dialect, task brief, schema/dataset reference, limits, grader reference |
| `api_mock_lab` | Assemble a request to a mock API | endpoints, examples, allowed methods, contract reference |
| `practice_submission` | Open BA artifact | task brief, expected deliverable, rubric reference, model-solution reference |
| `glossary` | Lesson vocabulary | term/definition/example list |
| `recap` | Summary and next steps | takeaways, next lesson reference |

Every block type must have a JSON Schema, renderer, validation rules, accessibility behavior, and automated tests before it is marked `supported` in the registry.

## 6. Public vs protected assessment data

Learner-facing package content and assessment secrets must be separated.

**Student payload may include:** prompt, scenario, options, examples, public hints, instructions, visible rubric criteria, starter files, and learning outcomes.

**Protected assessment payload may include:** correct option identifiers, scoring weights, hidden test cases, SQL expected outputs, BPMN validator rules that would reveal the target solution, and delayed model solutions.

The API returns only the fields needed for the current learner state. It must not serialize correct answers or protected grader definitions into the initial course response. This is a learning-platform integrity control, not a promise of proctoring or cheating prevention.

## 7. Interactive lab contracts

### 7.1 BPMN Lab

The `bpmn_lab` block references the BPMN tool adapter; it does not implement a diagram editor inside the course content.

Minimum learner interaction:
- open a starter diagram or blank canvas;
- add and edit Start/End Events, Tasks, Gateways, Sequence Flows, Pools, and Lanes;
- connect elements and edit labels/properties;
- undo/redo;
- autosave and resume;
- submit the model;
- receive structural findings and rubric guidance;
- export BPMN 2.0 XML.

The block payload describes the scenario, permitted element palette, starter XML, public instructions, and references to validation/rubric resources. The tool adapter owns BPMN XML parsing, model persistence, rendering, and editor interactions.

**Library note:** `bpmn-js` is the current implementation candidate. Its license requires the bpmn.io watermark/source attribution to remain visible and unmodified. Product design must accommodate this or select a different implementation after license review. See the SRS technical notes and ADR-004.

### 7.2 SQL Playground

The `sql_lab` block references a SQL tool adapter and a seeded educational dataset.

Minimum learner interaction:
- inspect a schema and table previews;
- read task instructions and examples;
- write and run SQL;
- see result rows and query errors;
- reset the dataset;
- inspect hints and retry;
- save query attempts and progress to the LMS.

The SQL runtime must be isolated from the production Supabase database. The current candidate is PGlite (PostgreSQL compiled to WebAssembly) in the browser, with an exercise-specific database. PGlite supports browser persistence through IndexedDB; the LMS still persists learner attempts/progress in the platform database. Dataset reset and browser-storage behavior must be explicitly tested.

The MVP is a practice environment, not a secure certification/proctoring environment. SQL restrictions, runtime limits, row limits, and memory limits must be tested. No query may reach production secrets or external network resources.

## 8. Course import / validation / publication workflow

1. Owner uploads a package archive or imports from an approved content repository.
2. The importer validates manifest syntax, schema version, IDs, file paths, block types, references, asset types/sizes, outcomes, assessment refs, and rubrics.
3. Validation produces blocking errors and non-blocking warnings with file path and JSON pointer.
4. Owner opens a learner-mode preview. Preview is not visible in the student catalogue.
5. Owner publishes the package as a new immutable course version.
6. New enrollments use the new published version. Existing enrollments remain on their pinned version unless an explicit migration is approved.
7. A rollback changes the catalogue's active version pointer; it does not mutate an already-published version.

## 9. Versioning and compatibility

- `schema_version` changes only when the package contract changes incompatibly.
- `package_version` changes for any content release (copy corrections, task changes, new lesson, asset changes).
- `block.type_version` changes when a block payload contract changes.
- A package declares minimum Learning Engine version and required block types.
- The importer rejects unsupported schema versions or unknown mandatory block types.
- Published course versions are immutable and addressed by stable IDs.
- Attempts and submissions always reference the exact course version and lesson/block IDs used when the student completed the work.

## 10. Authoring approach for MVP

MVP recommendation: content is maintained as structured package files in a private content repository. The Owner Panel supports **Import → Validate → Preview → Publish** and shows version history. It is not a full drag-and-drop course builder.

This creates a clean separation now and avoids building a complex CMS before the lesson model and block library stabilize. A visual course-authoring interface can be added later without changing the runtime package contract.

## 11. Acceptance checks for course decoupling

- A valid package with an existing block type can be imported and published without changing or redeploying platform code.
- A package with an unsupported block type or incompatible schema is rejected with a precise report.
- Preview renders the package in the real Course Player using learner permissions.
- Publishing creates a new immutable course version.
- Existing student progress remains linked to the prior course version after a content update.
- Student API responses do not contain protected answer keys or hidden grader definitions before submission.
- BPMN and SQL blocks use the shared tool adapters; they do not contain embedded executable code.
- Replacing one course package does not change any other course package or platform configuration.
