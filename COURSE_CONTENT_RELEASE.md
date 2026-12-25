# CareerOS Academy — Course Content Release

Release date: 2026-12-25

## What changed in course content

The eight canonical Course Packages now contain **40 lesson-specific practitioner field guides** — one new applied rich-text block in every lesson. The new blocks are placed before the worked example so the sequence remains: concept → deeper explanation → applied decision-making → worked example → assessment/practice.

Each lesson also gained one measurable, task-oriented learning outcome and five minutes of guided study time. The lesson duration in each manifest entry and the course total were updated together. The protected answer keys and model solutions were not moved into public lesson content.

The additional material focuses on transferable BA/SA work products and decisions, not filler:
- **Requirements Engineering:** change impact matrix, vertical slicing, discovery evidence, requirement quality and validation session protocol.
- **Agile Delivery:** refinement checklist, operational Jira workflow, change decisions, story-map release slices and four flow metrics.
- **SQL and Data Analysis:** join grain/fan-out checks, CTE/window reasoning, tie-breakers, data profiling and metric reconciliation.
- **BPMN 2.0:** collaboration boundaries, event semantics, As-Is/To-Be experiments, KPI definitions and compensation paths.
- **REST API and Integrations:** method semantics, OpenAPI contract review, timeouts/retries, object-level access and webhook replay/deduplication.
- **System Analysis and UML:** system boundaries, system-of-record ownership, ERD constraints, sync/async trade-offs, sequence retry paths and state transition tables.
- **Job Readiness:** case-interview structure, evidence-based CV bullets, application funnel, technical case walkthrough and vacancy fit matrix.
- **Portfolio Workshop:** one-page case narrative, evidence matrix, capstone consistency review, honest Amp project framing and actionable review findings.

## Immutable package versions

| Course | Package version | Lessons | Updated duration |
|---|---:|---:|---:|
| Agile Delivery | 1.1.4 | 5 | 225 min |
| REST API and Integrations | 1.0.4 | 5 | 230 min |
| BPMN 2.0 | 1.0.4 | 5 | 230 min |
| Job Readiness | 1.0.4 | 5 | 225 min |
| Portfolio Workshop | 1.0.4 | 5 | 235 min |
| Requirements Engineering | 1.1.4 | 5 | 230 min |
| SQL and Data Analysis | 1.1.4 | 5 | 235 min |
| System Analysis and UML | 1.0.4 | 5 | 230 min |

All eight ZIPs are regenerated from `course-packages/` before Windows release bundling and Docker image construction. The production package validator is used during archive generation.

## Authoritative and maintained references

These links are reading references for the curriculum. They are not a replacement for project-specific analysis or the team's own agreements.

- **Business analysis:** [IIBA Business Analysis Standard](https://www.iiba.org/TheStandard) and [BABOK Guide](https://www.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/).
- **Scrum:** [Official Scrum Guide — November 2020](https://scrumguides.org/scrum-guide.html).
- **Kanban and flow:** [The Kanban Guide — v2025.5 (May 2025)](https://kanbanguides.org/the-kanban-guide/). It defines WIP, Throughput, Work Item Age and Cycle Time as the minimum flow metrics.
- **BPMN:** [OMG BPMN 2.0.2 specification](https://www.omg.org/spec/BPMN/2.0.2).
- **HTTP semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html).
- **HTTP API error format:** [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html).
- **OpenAPI:** [OpenAPI Specification v3.2.1](https://spec.openapis.org/oas/v3.2), released 10 September 2026. Check actual generator and gateway support before adopting features from a new version.
- **API security:** [OWASP API Security project](https://api-security.owasp.org/) and [2023 Top 10 release note](https://owasp.github.io/blog/2023/07/03/owasp-api-top10-2023).
- **SQL:** [PostgreSQL 18 — table expressions and joins](https://www.postgresql.org/docs/18/queries-table-expressions.html) and [window functions](https://www.postgresql.org/docs/18/functions-window.html).
- **UML:** [OMG UML 2.5.1 specification](https://www.omg.org/spec/UML/2.5.1).

## Quality boundaries

The new material is authored as applied learning content and validated against the Course Package schema/importer. It has not yet been reviewed by an external IIBA/OMG-certified instructor, and it does not claim certification or official endorsement. Student pilot feedback and a live instructor review remain part of the next quality cycle.
