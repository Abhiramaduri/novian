# ITSM Platform — Software Requirements Specification

Author: Abhiram · Version 1.0 (Draft) · 14 December 2026

**Status:** proposed baseline. Targets, durations and thresholds are design assumptions until validated. Release tags used everywhere: **M** = MVP, **R1** = first complete release, **A** = advanced enhancement, **F** = future (do not build now).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 14 Dec 2026 | Initial baseline |

## Contents

1. Introduction
2. Purpose and scope
3. Definitions and abbreviations
4. Overall product description
5. User classes and permissions
6. Operating environment
7. Functional requirements
8. Non-functional requirements
9. Detailed module specifications
10. Use cases and workflows
11. System architecture
12. Database design
13. API specification
14. Security requirements
15. External integrations
16. Error handling and failure scenarios
17. Testing and acceptance criteria
18. Development phases
19. Risks, assumptions, constraints and open decisions
20. Future enhancements

## 1. Introduction

This document is the primary development reference for a web-based IT Service Management (ITSM) platform for one organisation's internal IT support. It takes inspiration from ServiceNow, Jira Service Management and Freshservice but deliberately implements a small subset.

**How to use it.** Implement by requirement ID. Where sections appear to conflict, Section 9 (behaviour) governs Section 7 (summary), and Section 12 (schema) and Section 13 (API) must be updated in the same change.

## 2. Purpose and scope

**Purpose:** centralise incident reporting and service requests, route them to the right team, enforce time commitments (SLAs), and give managers trustworthy operational data.

**In scope:** authentication and roles, incidents, service requests with approvals, assignment, SLAs and escalation, comments and attachments, knowledge base, notifications, analytics, audit, search, problem records, and an optional AI assistant.

**Out of scope:** asset management/CMDB, change and release management, multi-tenancy, SSO, email-to-ticket, chat integrations, telephony, mobile apps, billing.

**Success criteria for the project:** a deployed, demonstrable MVP with correct authorisation, a correct SLA engine, automated tests in CI, and documentation that explains the design trade-offs. A small product that works is worth more than a large one that half works.

## 3. Definitions and abbreviations

| Term | Meaning |
|---|---|
| Incident | Something that worked is broken or degraded. Goal: restore service quickly. |
| Service request | A request for something standard (access, software, hardware). Goal: fulfil it, possibly after approval. |
| Problem | The underlying cause of one or more incidents. Not a ticket; has no SLA clock. Goal: find the cause and fix it permanently. |
| Ticket | Collective term for incidents and service requests only. |
| Known error | A problem with an identified cause and documented workaround. |
| Response time | Time from clock start to the first human agent response visible to the requester. |
| Resolution time | Business time from clock start to resolution, excluding paused and resolved periods. |
| Business minutes | Minutes inside the working hours of the applicable calendar, excluding holidays. |
| Requester | The user who raised a ticket, whatever their role. |
| SLA / RBAC / RAG | Service level agreement / role-based access control / retrieval-augmented generation |
| RPO / RTO | Maximum tolerable data loss / maximum time to restore |

## 4. Overall product description

### 4.1 Product perspective

A standalone single-page application backed by a REST API, one relational database, background workers and (from R1) a WebSocket channel. It is built as a **modular monolith**.

### 4.2 Product functions

Intake → categorise → prioritise → route → work → resolve → confirm → close → learn (knowledge, problems, analytics).

### 4.3 Design principles

- The server is the only authority on permissions, state transitions and time calculations.
- Every state change is atomic and leaves history.
- Automation and AI may suggest or notify; they never silently make consequential decisions.
- Background work is safe to run twice.
- Configuration is data (categories, SLA policies, calendars); the ticket state machine is code.

## 5. User classes and permissions

### 5.1 User classes

| Role | Typical use | Technical skill assumed |
|---|---|---|
| Employee | Raises and tracks own tickets, reads knowledge base | Low |
| IT Support Agent | Works team queue and assigned tickets | High |
| IT Manager | Oversees teams they manage: assignment, SLA, escalations, reports | Medium to high |
| System Administrator | Users, configuration, audit review | High |

One role per user in this release. Everyone can also act as a requester. **Approver** is not a role: it is a relationship (department head or team manager) checked per request.

### 5.2 Permission matrix

| Capability | Employee | Agent | Manager | Admin |
|---|---|---|---|---|
| Create ticket, view own tickets | Yes | Yes | Yes | Yes |
| View other tickets | No | Own teams or assigned to self | Teams they manage | All, read-only |
| Public comment | Own | In scope | In scope | Own only |
| Read/write internal notes | No | In scope | In scope | Read only |
| Accept from queue | No | Own teams | No | No |
| Assign or reassign | No | Release or transfer own ticket | Managed teams | No |
| Work and resolve | No | Assigned only | Assigned to self only | No |
| Override priority | No | Assigned only | Managed teams | No |
| Publish knowledge | No | Draft and submit | Publish | Publish |
| View analytics | No | Own metrics | Managed teams | All |
| Manage users, categories, SLA, calendars | No | No | No | Yes |
| View audit log | No | Per-ticket history in scope | Per-ticket history in scope | Full |

### 5.3 Resource-level rules

- **BR-001** Every list and detail query starts from a scoped queryset (`Ticket.objects.visible_to(user)`). Filtering after fetching is forbidden.
- **BR-002** A ticket outside the user's scope returns 404, not 403, to prevent enumeration.
- **BR-003** On a ticket a staff member raised, they are treated only as requester: no internal notes, no assignment to self, no resolving, no approving.
- **BR-004** Internal notes and internal attachments are excluded at query level for requesters, including in search, exports, emails, WebSocket events and AI prompts.
- **BR-005** Deactivating a user ends their sessions and sockets, and returns their open tickets to the team queue with a manager notification. Records are never deleted.
- **BR-006** Frontend route guards are a usability feature only.

## 6. Operating environment

| Layer | Choice | Note |
|---|---|---|
| Backend | Python 3.12 or later, Django 5.2 LTS, Django REST Framework | [5.2 LTS has security support to April 2028](https://www.djangoproject.com/download/); choose it over 6.x for stability |
| Database | PostgreSQL 16 or later with `pg_trgm`, `citext`, later `pgvector` | No separate vector database |
| Async | Redis, Celery worker and Celery beat | Beat must run as exactly one instance |
| Real time | Django Channels on an ASGI server (R1) | |
| Frontend | React, TypeScript, Vite, Tailwind CSS | TanStack Query suggested for server state |
| Storage | Private S3-compatible bucket (MinIO locally) | |
| Delivery | Docker Compose, GitHub Actions, OpenAPI via drf-spectacular | Pin exact dependency versions |
| Browsers | Current and previous major Chrome, Edge, Firefox, Safari | Responsive from 360 px width |

## 7. Functional requirements

### 7.1 Authentication and user management

| ID | Requirement | Rel |
|---|---|---|
| FR-001 | Email and password login and logout using server-side sessions. | M |
| FR-002 | No self-registration; administrators create users, who set a password through a one-time link. | M |
| FR-003 | Password recovery with a single-use link valid for 1 hour; identical response whether or not the email exists. | M |
| FR-004 | Backend RBAC plus resource-level rules (Section 5). | M |
| FR-005 | Users view and edit name, phone and notification preferences; only admins change role, department or status. | M |
| FR-006 | Admins manage departments (with head), teams (with manager) and team membership. | M |
| FR-007 | Admins deactivate and reactivate accounts, subject to BR-005. | M |
| FR-008 | The last active administrator cannot be deactivated or demoted. | M |

### 7.2 Incident management

| ID | Requirement | Rel |
|---|---|---|
| FR-010 | Employees create incidents with title, description, category, impact, urgency and optional attachments. | M |
| FR-011 | Each ticket receives a unique readable number (`INC-000123`). | M |
| FR-012 | Priority is calculated from impact and urgency (9.2); authorised staff may override with a reason. | M |
| FR-013 | Status changes only through allowed transitions (9.1). | M |
| FR-014 | Public comments and internal notes; comments are immutable after posting. | M |
| FR-015 | Attachments with validation and permission-checked download. | M |
| FR-016 | Resolving requires a resolution code, notes and optional troubleshooting steps. | M |
| FR-017 | Requester confirms or reopens a resolved ticket; unanswered tickets auto-close after 3 business days. | M |
| FR-018 | Closed tickets cannot reopen; a linked follow-up ticket is created instead. | M |
| FR-019 | Requester may cancel a ticket while it is New or Pending Approval. | M |

### 7.3 Service request management

| ID | Requirement | Rel |
|---|---|---|
| FR-020 | Service requests are a distinct type (`REQ-` numbers), raised from predefined catalogue categories. | M |
| FR-021 | Each category defines a form schema, default team and optional fulfilment checklist. | M |
| FR-022 | A category may require approval by the department head or fulfilment team manager. | R1 |
| FR-023 | Rejection requires a reason and is final; the requester may raise a new request. | R1 |
| FR-024 | Agents tick checklist items; all mandatory items must be complete before resolution. | R1 |
| FR-025 | Request priority defaults from the category; employees do not set impact or urgency. | M |

### 7.4 Assignment

| ID | Requirement | Rel |
|---|---|---|
| FR-030 | New tickets route to the category's default team, or a fallback Service Desk team. | M |
| FR-031 | Managers assign and reassign; agents accept from their team queue. | M |
| FR-032 | An assignee must be an active agent or manager in the ticket's team and not the requester. | M |
| FR-033 | Every assignment change is recorded with actor and reason; reason is mandatory for reassignment. | M |
| FR-034 | Optional per-team least-loaded auto-assignment. | R1 |
| FR-035 | Agents set availability; unavailable agents are skipped by automation. | R1 |

### 7.5 SLA management

| ID | Requirement | Rel |
|---|---|---|
| FR-040 | Separate response and resolution clocks per ticket. | M |
| FR-041 | Policies by ticket type and priority, with optional category override. | M |
| FR-042 | Calendars with time zone, weekly working hours, holidays and a 24x7 option. | M |
| FR-043 | Due times calculated in business minutes; a countdown is displayed. | M |
| FR-044 | Resolution clock pauses and resumes as specified in 9.3. | M |
| FR-045 | Warning at a configurable percentage (default 75%) of target consumed. | M |
| FR-046 | Breaches detected within 2 minutes and recorded once. | M |
| FR-047 | Escalation notifications to assignee and team manager. | M |
| FR-048 | Clock history retained for reporting; policy edits are not retroactive. | M |
| FR-049 | Escalations can be acknowledged by the assignee or manager. | R1 |

### 7.6 Knowledge management

| ID | Requirement | Rel |
|---|---|---|
| FR-050 | Create and edit Markdown articles with categories. | R1 |
| FR-051 | Publication states: Draft, In Review, Published, Archived. | R1 |
| FR-052 | Visibility: All Employees or Staff Only. | R1 |
| FR-053 | Full-text search over permitted published articles. | R1 |
| FR-054 | Agents link articles to tickets. | R1 |
| FR-055 | Suggested articles shown while an employee types a ticket title. | R1 |

### 7.7 Notifications and real time

| ID | Requirement | Rel |
|---|---|---|
| FR-060 | In-app notification list with read/unread state (polled in MVP). | M |
| FR-061 | Events: created, assigned, public comment, status change, approval needed, SLA warning, SLA breach, escalation. | M |
| FR-062 | Email delivery with retries. | R1 |
| FR-063 | Per-event, per-channel preferences; in-app SLA breach alerts cannot be disabled. | R1 |
| FR-064 | Users are not notified of their own actions; duplicates are suppressed. | M |
| FR-120 | Authenticated WebSocket channel pushes notification and ticket-change events. | R1 |
| FR-121 | Open ticket views refresh when the ticket changes. | R1 |
| FR-122 | Client reconnects with backoff and resynchronises over REST. | R1 |

### 7.8 Analytics, audit and search

| ID | Requirement | Rel |
|---|---|---|
| FR-070 | Dashboard: volume, open and resolved counts, category distribution, agent workload. | R1 |
| FR-071 | Average and median response and resolution time; SLA compliance. | R1 |
| FR-072 | Date-range, team, category and priority filters; CSV export. | R1 |
| FR-073 | Recurring-incident report. | A |
| FR-074 | Trend analysis over time. | A |
| FR-080 | Audit logins, ticket changes, assignment, permission and configuration changes. | M |
| FR-081 | Entries record actor, action, object, before/after values, time and request ID. | M |
| FR-082 | Audit data is append-only through the application and database role. | M |
| FR-083 | Admin audit viewer with filters. | R1 |
| FR-090 | Filter by type, status, priority, category, requester department, team and assignee. | M |
| FR-091 | Sorting and pagination. | M |
| FR-092 | PostgreSQL full-text search on number, title, description and visible comments (comments from R1). | M |

### 7.9 Advanced features and feedback

| ID | Requirement | Rel |
|---|---|---|
| FR-100 | Assistant answers only from retrieved, permitted knowledge articles. | A |
| FR-101 | Every answer cites its source articles. | A |
| FR-102 | With insufficient evidence the assistant says so and offers a ticket. | A |
| FR-103 | Conversation context is kept per session. | A |
| FR-104 | Escalation produces an editable ticket draft; the user submits it. | A |
| FR-105 | Per-user usage limits and keyword-search fallback. | A |
| FR-106 | Users rate answers helpful or not helpful. | A |
| FR-110 | Suggest category, impact, urgency and team for new incidents. | A |
| FR-111 | Suggestions require explicit human acceptance. | A |
| FR-112 | Show possible duplicates; a human decides. | A |
| FR-113 | Record suggestion, model, prompt version and decision. | A |
| FR-114 | Ticket creation and work continue if AI is unavailable. | A |
| FR-130 | Automated reminders for tickets awaiting the requester; auto-resolve after 5 business days with reason. | R1 |
| FR-131 | Admin rules of trigger, conditions and whitelisted actions. | A |
| FR-132 | No user-supplied code; rule actions cannot trigger further rules. | A |
| FR-133 | Rule executions are logged with outcome. | A |
| FR-140 | Managers and agents create problem records and link incidents. | A |
| FR-141 | Record root cause, workaround and permanent fix. | A |
| FR-142 | Known errors can produce a draft knowledge article. | A |
| FR-143 | Recurrence suggestion when a configurable threshold is met. | A |
| FR-150 | Requester rates a resolved or closed ticket 1–5 once, within 7 days. | R1 |

## 8. Non-functional requirements

**Load assumption for all targets:** 500 registered users, 50 concurrent, 100,000 tickets, a single modest server (about 2 vCPU, 4 GB RAM).

| ID | Area | Requirement and verification |
|---|---|---|
| NFR-001 | Performance | p95 below 500 ms for ticket list and detail; load test with seeded data. |
| NFR-002 | Performance | p95 below 800 ms for writes, excluding file transfer. |
| NFR-003 | Performance | p95 below 1.5 s for search and 3 s for a 90-day dashboard. |
| NFR-004 | Real time | 95% of events delivered within 3 s of commit (R1). |
| NFR-005 | AI | 20 s hard timeout; non-AI functions unaffected by AI failure. |
| NFR-006 | Scalability | Stateless web processes; sessions in the database or cache; workers scale separately. |
| NFR-007 | Availability | Proposed 99.0% monthly for a demo deployment; not a contractual guarantee. |
| NFR-008 | Reliability | Tasks are idempotent and retry at most 5 times with exponential backoff; failures are visible. |
| NFR-009 | Consistency | Ticket change, history, SLA update, audit entry and outbox event commit in one transaction. |
| NFR-010 | Concurrency | Stale writes are rejected with 409; no lost updates. |
| NFR-011 | Maintainability | At least 80% line coverage overall and 95% on SLA, permissions and state machine; lint and type checks in CI. |
| NFR-012 | Observability | Structured JSON logs with request ID; health and readiness endpoints; error tracking; alert if beat heartbeat is over 5 minutes old. |
| NFR-013 | Recovery | Daily encrypted backup, 14-day retention; RPO 24 h, RTO 4 h; restore tested before release and monthly. |
| NFR-014 | Accessibility | Aim for [WCAG 2.2](https://www.w3.org/TR/WCAG22/) AA: keyboard access, labels, contrast, status not shown by colour alone. |
| NFR-015 | Usability | A new employee submits an incident in under 2 minutes without help (test with 5 people). |
| NFR-016 | Privacy | Collect minimum personal data; synthetic data only in development and demos; documented retention. |
| NFR-017 | API | Versioned `/api/v1`; breaking changes need a new version; OpenAPI schema validated in CI. |
| NFR-018 | Security | Meets Section 14 (SEC-001 onward). |

## 9. Detailed module specifications

### 9.1 Ticket lifecycle

One status set serves both ticket types. All changes go through one service function, `TicketService.transition()`, which locks the row, checks version, permission and guard, then writes history, SLA changes, audit and outbox in one transaction. No other code writes `status`.

```mermaid
stateDiagram-v2
  [*] --> NEW: created
  [*] --> PENDING_APPROVAL: request needs approval
  PENDING_APPROVAL --> NEW: approved
  PENDING_APPROVAL --> REJECTED: rejected
  PENDING_APPROVAL --> CANCELLED: cancelled
  NEW --> ASSIGNED: assign or accept
  NEW --> CANCELLED: cancelled
  ASSIGNED --> NEW: unassigned
  ASSIGNED --> IN_PROGRESS: start
  ASSIGNED --> PENDING_USER: need information
  ASSIGNED --> PENDING_VENDOR: waiting on vendor
  IN_PROGRESS --> ASSIGNED: reassigned
  IN_PROGRESS --> PENDING_USER: need information
  IN_PROGRESS --> PENDING_VENDOR: waiting on vendor
  PENDING_USER --> IN_PROGRESS: reply or resume
  PENDING_VENDOR --> IN_PROGRESS: resume
  PENDING_USER --> RESOLVED: no response auto-resolve
  IN_PROGRESS --> RESOLVED: resolve
  RESOLVED --> IN_PROGRESS: reopen
  RESOLVED --> NEW: reopen, assignee unavailable
  RESOLVED --> CLOSED: confirm or auto-close
  CLOSED --> [*]
  REJECTED --> [*]
  CANCELLED --> [*]
```

| From → To | Who | Guard and effect |
|---|---|---|
| PENDING_APPROVAL → NEW | Approver | Not own request; SLA clocks start now |
| PENDING_APPROVAL → REJECTED | Approver | Reason required; terminal |
| NEW or PENDING_APPROVAL → CANCELLED | Requester, manager | Clocks cancelled |
| NEW → ASSIGNED | Manager, accepting agent, auto-assign | Assignee satisfies FR-032 |
| ASSIGNED → NEW | Assignee (release), manager | Reason required |
| ASSIGNED → IN_PROGRESS | Assignee | |
| IN_PROGRESS → ASSIGNED | Manager, assignee (transfer) | Only through reassignment |
| ASSIGNED or IN_PROGRESS → PENDING_USER | Assignee | Public comment required |
| ASSIGNED or IN_PROGRESS → PENDING_VENDOR | Assignee | Reason required |
| PENDING_* → IN_PROGRESS | Assignee; system on requester reply (PENDING_USER) | Resume clock |
| IN_PROGRESS → RESOLVED | Assignee | Resolution record; mandatory checklist done |
| PENDING_USER → RESOLVED | System (R1) | 5 business days silent after 2 reminders |
| RESOLVED → IN_PROGRESS or NEW | Requester | Reason required; before closure |
| RESOLVED → CLOSED | Requester, manager, system | System after 3 business days |
| ASSIGNED, IN_PROGRESS, PENDING_* → CANCELLED | Manager | Reason required, e.g. duplicate |

Any other pair returns 409 `invalid_transition`. Reassigning a PENDING ticket keeps its status.

### 9.2 Priority

| Impact \ Urgency | High | Medium | Low |
|---|---|---|---|
| High (department or organisation) | P1 | P2 | P3 |
| Medium (team) | P2 | P3 | P4 |
| Low (one person) | P3 | P4 | P4 |

The form asks plain questions ("Who is affected?", "Can you still work?") rather than showing the words impact and urgency. An override needs a reason, sets `priority_overridden`, and is not undone by later impact edits. Every priority change is audited and triggers SLA recalculation. Watch for inflation: employees tend to overstate urgency, so triage can correct it.

### 9.3 SLA engine

**Default policies (configurable assumptions).** Default calendar: Monday to Friday, 09:00–18:00 Asia/Kolkata (540 business minutes a day). P1 uses a 24x7 calendar.

| Priority | Response | Resolution | Calendar |
|---|---|---|---|
| P1 | 15 min | 240 min (4 h) | 24x7 |
| P2 | 60 min | 480 min (8 business h) | Business |
| P3 | 240 min | 1,620 min (3 business days) | Business |
| P4 | 540 min | 2,700 min (5 business days) | Business |

**Policy selection:** most specific active match on (ticket type, priority, category), then (type, priority). Target minutes, calendar and pause settings are copied onto the clock, so later policy edits do not rewrite history.

**Response** stops at the first public comment by an agent or manager other than the requester, or at resolution if earlier. Automated messages never count. **Resolution** stops at RESOLVED.

**Timer behaviour**

| Event | Response clock | Resolution clock |
|---|---|---|
| Ticket created | Starts | Starts |
| Approval pending | Not started | Not started |
| PENDING_USER | Keeps running (normally already met by the required comment) | Paused |
| PENDING_VENDOR | Unaffected | Runs, unless policy `pause_on_vendor` (default false) |
| Resume | Unaffected | Resumes with consumed time retained |
| Reassignment | No change | No change |
| Priority change | Recalculate if not stopped | Recalculate with new target minus consumed |
| RESOLVED | Stops | Stops; outcome fixed |
| Reopened | Not restarted | Resumes; resolved period not counted; an earlier breach remains |
| CANCELLED or REJECTED | Cancelled | Cancelled; excluded from compliance |
| Calendar or holiday change | Running clocks recalculated by a job | Same; stopped clocks untouched |

If recalculation leaves no remaining time and no breach exists, record the breach at the time of the change with reason `reprioritised`, so reports can separate it.

**Calculation.** Two pure functions, fully unit-tested: `add_business_minutes(start, minutes, calendar)` and `business_minutes_between(a, b, calendar)`. Store all timestamps in UTC; apply the calendar in its own time zone. Each clock keeps `consumed_minutes`, `running_since`, `due_at` and `warn_at`. On pause, add the elapsed business minutes to consumed and clear the due times. On resume, compute them from target minus consumed.

**Worked test vectors** (business calendar, IST)

| Case | Expected result |
|---|---|
| P2 created Friday 17:30, response 60 min | Due Monday 09:30 |
| P2 created Friday 17:30, resolution 480 min | Due Monday 16:30 (30 min Friday + 450 Monday) |
| Same, Monday a holiday | Due Tuesday 16:30 |
| P3 created Monday 10:00, paused Monday 12:00, resumed Wednesday 09:00 | 120 consumed, 1,500 left, due Friday 16:00 |
| Created Saturday 11:00, response 60 min | Due Monday 10:00 |

**Detection and escalation.** A Celery beat task runs every 60 seconds and selects running clocks where `warn_at` or `due_at` has passed and is not yet recorded, using `SELECT ... FOR UPDATE SKIP LOCKED`. Do not schedule one far-future Celery ETA task per ticket: with a Redis broker, tasks delayed beyond the visibility timeout can be redelivered, and every pause would require revoking them. When a clock stops after `due_at` but before the scanner ran, the stop path sets `breached_at = due_at`.

| Level | Trigger | Notify |
|---|---|---|
| 1 | Warning threshold (75%) | Assignee, or team manager if unassigned |
| 2 | Breach | Assignee and team manager |

A unique constraint on (clock, level) makes escalation idempotent. A level stays recorded even if the clock is later recalculated.

### 9.4 Assignment

- **Routing:** category default team, else the Service Desk team (cannot be deleted).
- **Accept:** first successful request wins; the second receives 409.
- **Least-loaded (R1):** among active, available members excluding the requester, pick the lowest weighted load (open tickets: P1 = 4, P2 = 3, P3 = 2, P4 = 1); tie goes to least recently assigned. Lock the team row during selection. If nobody qualifies, leave in queue and notify the manager.
- **Team transfer:** clears the assignee, sets NEW (or keeps PENDING status), records history.

### 9.5 Comments and attachments

Comments are immutable; corrections are new comments. Allowed on any non-terminal ticket and on RESOLVED. Attachments: PDF, PNG, JPG, TXT, LOG, DOCX, XLSX; 10 MB each; 10 per ticket. Check extension and file signature; generate the storage key; keep the bucket private. Download goes through an authorised endpoint that returns a 60-second signed URL with `Content-Disposition: attachment`. MVP records `scan_status = SKIPPED`; R1 adds ClamAV and serves only `CLEAN` files.

### 9.6 Resolution, closure and reopening

Resolution codes: `FIXED`, `WORKAROUND`, `FULFILLED`, `NOT_REPRODUCIBLE`, `DUPLICATE`, `NO_RESPONSE`. Reopening marks the previous resolution superseded (kept for history), increments `reopen_count`, and returns to the same assignee if still eligible. Auto-close counts business days on the default calendar. After closure, "Create follow-up" sets `related_ticket_id`.

### 9.7 Service requests and approvals

`form_schema` is a JSON list of fields (`key`, `label`, `type` of text, number, date, select or boolean, `required`, `options`). The server validates submissions against it and stores the answers with a schema snapshot. A request has at most one approval step. Approver: department head or fulfilment team manager per category; if that person is the requester or missing, the other; failing both, an administrator. Pending approvals get a daily reminder; no auto-approval.

### 9.8 Authentication

Use Django sessions in `HttpOnly`, `Secure`, `SameSite=Lax` cookies with CSRF protection, served from the same origin as the SPA. This is preferred over JWT in browser storage: sessions are revocable, not readable by scripts and work with Channels. Idle timeout 8 hours; rotate on login; invalidate all sessions on password change or deactivation.

### 9.9 Knowledge management

Draft → In Review → Published → Archived; In Review can return to Draft. Agents draft; managers or admins publish. Editing a published article returns it to In Review while the last published text stays live. Store the live text and the draft separately. Only published, permitted articles appear to employees, in search or in AI retrieval.

### 9.10 Notifications and real time

The business transaction writes an `OutboxEvent`. A worker expands it into notifications with a unique `dedupe_key` (event + recipient), then sends email (R1) with up to 5 retries. Exactly-once email is not guaranteed; a rare duplicate is possible after a worker crash. Emails carry ticket number, title and link, never internal notes.

WebSocket events are hints only, for example `{"type":"ticket.changed","ticket":"INC-000123","version":7}`. The client refetches through REST, so authorisation stays in one place. The server chooses recipients; clients join only their own user group. Validate the Origin header.

### 9.11 Analytics definitions

| Metric | Definition |
|---|---|
| Volume | Tickets created in range |
| Backlog | Tickets not RESOLVED, CLOSED, CANCELLED or REJECTED at a point in time |
| Response or resolution time | Business minutes consumed; show median and mean |
| SLA compliance | Met / (met + breached) for clocks stopped in range; cancelled excluded |
| Open breaches | Running clocks already breached, reported separately |
| Agent workload | Current open tickets and weighted load |

Mixed calendars make averages across priorities misleading, so always allow grouping by priority. Do not rank agents by a single score: it rewards cherry-picking easy tickets and premature closure.

### 9.12 Audit and search

The audit log records who changed what, never passwords, tokens or full comment bodies. A database trigger rejects updates and deletes. This stops the application from altering history; it does not stop a database superuser. Search uses a PostgreSQL `tsvector` with a GIN index, applied after the permission scope. Internal notes are searched only in staff scope.

### 9.13 Problem management and workflow rules (A)

Problem states: OPEN → INVESTIGATING → KNOWN_ERROR → RESOLVED → CLOSED. Entering KNOWN_ERROR needs root cause and workaround; RESOLVED needs a permanent fix. Resolving a problem never auto-resolves incidents. Recurrence suggestion: 5 or more unlinked incidents in one category within 14 days.

Workflow rules: triggers (created, status changed, SLA warned or breached); conditions on a fixed field list with `eq`, `ne`, `in`; actions `notify_role`, `set_team`, `add_internal_note`. Rules cannot change status or priority, and rule actions do not fire rules.

### 9.14 AI support assistant (A)

```mermaid
flowchart TD
  Q[Employee question] --> G{Quota and input checks}
  G -->|fail| K[Keyword search fallback]
  G -->|pass| R[Embed and retrieve permitted published chunks]
  R --> S{Similarity above threshold}
  S -->|no| T[State no reliable article and offer ticket]
  S -->|yes| L[LLM answers from chunks with citations]
  L --> V{Citations match retrieved set}
  V -->|no or timeout| K
  V -->|yes| A[Show answer, sources and Create ticket button]
```

- **Input:** question, last 6 turns, up to 5 chunks. **Output:** answer, cited article IDs, `sufficient` flag.
- **Indexing:** on publish, chunk, embed and store with content hash and model name; delete chunks immediately on unpublish.
- **Permissions:** filter by visibility inside the retrieval query, never by asking the model to withhold.
- **Injection:** article and user text are untrusted. The assistant has no tools and can change nothing.
- **Privacy:** never send internal notes or ticket history; mask emails and phone numbers before calling the provider.
- **Evaluation:** a fixed set of at least 50 questions, including unanswerable ones; proposed targets are retrieval hit@5 of 85% and fewer than 5% unsupported answers. Citations reduce but do not eliminate fabrication.

### 9.15 AI-assisted classification (A)

Input is title, description and the list of valid categories and teams. Output is schema-validated JSON: category, impact, urgency, team and a short reason. Priority still comes from the matrix. Values outside the lists are discarded. Suggestions appear to agents during triage and apply only on acceptance. Do not display model self-reported confidence as a probability; it is not calibrated. Track acceptance rate per field and switch off fields that are usually rejected.

Duplicate detection starts without an LLM: `pg_trgm` similarity on titles of open incidents in the same category from the last 72 hours. Compare against embeddings only if this proves inadequate. Never auto-merge. Do not show an employee other people's tickets as duplicates.

## 10. Use cases and workflows

### UC-01 Employee reports an incident (M)

- **Actors:** Employee, system. **Precondition:** active, logged in.
- **Main:** choose category; enter title, description, impact and urgency; attach files; submit. System validates, computes priority, numbers the ticket, routes it, creates SLA clocks, writes history, audit and outbox, and returns the number.
- **Alternatives:** suggested articles solve the issue and nothing is submitted (R1); auto-assignment picks an agent (R1).
- **Failures:** invalid input gives field errors; a failed attachment leaves the ticket created and offers retry; a repeated submit with the same idempotency key returns the original; broker down leaves the outbox pending until the sweep.
- **Postcondition:** one ticket in NEW or ASSIGNED with two running clocks.

```mermaid
sequenceDiagram
  actor E as Employee
  participant API
  participant DB as PostgreSQL
  participant W as Celery worker
  E->>API: POST /tickets with Idempotency-Key
  API->>DB: ticket, incident, clocks, history, audit, outbox in one transaction
  API-->>E: 201 INC-000123
  API->>W: enqueue after commit
  W->>DB: create notifications, mark outbox processed
```

### UC-02 Employee submits a service request (M; approval R1)

- **Actors:** Employee, approver, system. **Precondition:** active catalogue category.
- **Main:** pick category; complete its form; submit. If approval is needed the request waits in PENDING_APPROVAL; approval moves it to NEW, starts clocks and routes it.
- **Alternatives:** no approval goes straight to NEW; requester cancels while pending.
- **Failures:** schema violation (400); no eligible approver falls back to admin; second decision on the same approval (409).
- **Postcondition:** request queued, rejected or cancelled.

### UC-03 Agent resolves an assigned ticket (M)

- **Actors:** Agent, requester. **Precondition:** ticket ASSIGNED to the agent.
- **Main:** open; post public acknowledgement (stops response clock); start work; add internal troubleshooting notes; resolve with code and notes. Requester is notified.
- **Alternatives:** request information (PENDING_USER), and the reply resumes work automatically; wait on a vendor; release or transfer with reason.
- **Failures:** stale version (409, reload and compare); ticket reassigned meanwhile (403 or 404); missing resolution notes or checklist (400 or 409).
- **Postcondition:** RESOLVED, clocks stopped with a recorded outcome.

### UC-04 Manager reassigns an unresolved ticket (M)

- **Actors:** Manager, old and new agent. **Precondition:** manager manages the ticket's team.
- **Main:** filter at-risk tickets; view workload; choose new assignee; give a reason. System validates, records history and notifies both agents.
- **Alternative:** transfer to another team.
- **Failures:** ineligible assignee (400); ticket already resolved (409).
- **Postcondition:** new owner; SLA clocks unchanged.

### UC-05 SLA warning and escalation (M)

- **Actors:** Celery beat, worker, assignee, manager. **Precondition:** running clock.
- **Main:** scanner finds `warn_at` passed, records level 1 and notifies. If still running at `due_at`, records breach and level 2.
- **Alternatives:** clock paused or stopped first, so nothing happens; unassigned ticket notifies the manager.
- **Failures:** task runs twice (unique constraint, no duplicate); beat down (heartbeat alert; on recovery the scan records `breached_at = due_at`, not the scan time).
- **Postcondition:** escalation and breach recorded once.

```mermaid
sequenceDiagram
  participant B as Celery beat
  participant W as Worker
  participant DB as PostgreSQL
  participant N as Notifications
  B->>W: scan every 60 s
  W->>DB: lock due clocks, skip locked
  W->>DB: set warned_at or breached_at, insert escalation and outbox
  W->>N: after commit, notify assignee and manager
```

### UC-06 Employee searches the knowledge base (R1)

- **Actors:** Employee. **Precondition:** logged in.
- **Main:** enter terms; receive ranked, permitted, published articles; open one.
- **Alternative:** no result offers "Create ticket" with the query prefilled.
- **Failures:** empty or overlong query (400); direct link to a staff-only or unpublished article (404).
- **Postcondition:** no data change apart from a view count.

### UC-07 AI assistant recommends a solution (A)

- **Actors:** Employee, assistant, LLM provider.
- **Main:** ask; retrieve; generate a cited answer; user rates it.
- **Alternatives:** insufficient evidence offers a ticket draft; user escalates at any time and edits the draft before submitting.
- **Failures:** timeout, provider error or quota falls back to keyword results; invalid citations discard the answer.
- **Postcondition:** conversation logged; no ticket unless the user submits one.

### UC-08 AI suggests category and priority (A)

- **Actors:** system, agent.
- **Main:** after creation a task stores suggestions; during triage the agent accepts or overrides each field; acceptance goes through the normal update services.
- **Alternative:** agent ignores them.
- **Failures:** invalid output is discarded and logged; ticket changed meanwhile marks the suggestion stale.
- **Postcondition:** decision recorded; no change without a human.

### UC-09 Recurring incident becomes a problem (A)

- **Actors:** Manager or agent, system.
- **Main:** recurrence report flags a cluster; user reviews and selects incidents; creates the problem; records root cause and workaround (KNOWN_ERROR); implements permanent fix; resolves and closes.
- **Alternative:** suggestion dismissed with a reason.
- **Failures:** incident already linked to another problem (409).
- **Postcondition:** incidents linked; their states unchanged.

### UC-10 Requester confirms resolution and gives feedback (M; rating R1)

- **Actors:** Requester, system.
- **Main:** open resolved ticket; confirm; ticket closes; rate 1–5 with optional comment.
- **Alternatives:** reopen with reason; no reply auto-closes after 3 business days, rating still possible within 7 days of resolution.
- **Failures:** auto-close races with reopen (row lock; the loser gets 409); second rating (409).
- **Postcondition:** CLOSED or reopened.

## 11. System architecture

```mermaid
flowchart LR
  U[React SPA] -->|HTTPS REST| P[Reverse proxy]
  U -->|WebSocket R1| P
  P --> A[Django ASGI app: DRF and Channels]
  A --> DB[(PostgreSQL)]
  A --> R[(Redis)]
  A --> S[(Object storage)]
  BT[Celery beat] --> R
  R --> W[Celery workers]
  W --> DB
  W --> S
  W --> M[Email provider]
  W -.->|A| L[LLM and embedding API]
  A -.->|A| L
```

| Component | Responsibility |
|---|---|
| React SPA | UI, form validation for convenience, no business authority |
| Reverse proxy | TLS, static files, request size limits, security headers |
| Django app | Authentication, authorisation, validation, domain services, API |
| Channels | Authenticated push of change hints |
| PostgreSQL | System of record, constraints, search, later vectors |
| Redis | Celery broker, Channels layer, cache, rate-limit counters; nothing irreplaceable |
| Workers and beat | Outbox dispatch, SLA scan, auto-close, email, AI jobs |
| Object storage | Attachment bytes |

### 11.1 Backend modules

| Django app | Owns |
|---|---|
| `core` | Base models, errors, pagination, outbox, idempotency |
| `accounts` | Users, departments, teams, auth, permission policies |
| `tickets` | Tickets, incidents, requests, lifecycle, comments, attachments, assignment, feedback |
| `sla` | Calendars, policies, clocks, escalation |
| `knowledge` | Articles, search, chunks |
| `notifications` | Notifications, preferences, email, WebSocket |
| `analytics` | Read-only queries |
| `audit` | Append-only log |
| `problems`, `automation`, `ai` | Advanced modules |

**Rules.** Views validate and delegate; business logic lives in `services.py`; read queries live in `selectors.py`. Modules call each other's services or react to outbox events, never write each other's tables. Signals are not used for business logic. The AI provider sits behind a small interface (`generate`, `embed`) with a fake implementation for tests.

**Why not microservices:** one developer, one database, strong transactional needs and no independent scaling requirement. Splitting would replace a database transaction with distributed failure handling.

## 12. Database design

Conventions: `bigint` identity primary keys unless stated; `timestamptz` in UTC; `created_at` and `updated_at` on mutable tables; foreign keys use `ON DELETE PROTECT`; tickets and users are never hard-deleted; enumerations stored as `varchar` with `CHECK` constraints.

```mermaid
erDiagram
  DEPARTMENT ||--o{ USER : contains
  USER ||--o{ TEAM_MEMBERSHIP : has
  SUPPORT_TEAM ||--o{ TEAM_MEMBERSHIP : has
  USER ||--o{ TICKET : requests
  SUPPORT_TEAM |o--o{ TICKET : queues
  TICKET_CATEGORY ||--o{ TICKET : classifies
  TICKET ||--o| INCIDENT : details
  TICKET ||--o| SERVICE_REQUEST : details
  TICKET ||--o{ APPROVAL : needs
  TICKET ||--o{ RESOLUTION : records
  TICKET ||--o{ COMMENT : has
  TICKET ||--o{ ATTACHMENT : has
  TICKET ||--o{ ASSIGNMENT_HISTORY : has
  TICKET ||--o{ STATUS_HISTORY : has
  TICKET ||--o{ SLA_TRACKING : timed_by
  SLA_POLICY ||--o{ SLA_TRACKING : applied_to
  SLA_TRACKING ||--o{ ESCALATION : raises
  CALENDAR ||--o{ SLA_POLICY : used_by
  TICKET ||--o| FEEDBACK : rated_by
  PROBLEM ||--o{ PROBLEM_INCIDENT : groups
  INCIDENT ||--o| PROBLEM_INCIDENT : linked
```

**Design decision:** a shared `Ticket` table with one-to-one `Incident` and `ServiceRequest` tables. Comments, attachments, history and clocks then use one real foreign key instead of generic relations. `Problem` is deliberately not a ticket.

### 12.1 Identity and configuration

| Entity | Key fields (type) | Constraints and indexes |
|---|---|---|
| User | email `citext`, full_name, password, role, department_id, job_title, phone?, timezone, is_active, is_available, last_login | unique email; index (role, is_active) |
| Department | name, head_id? → User, is_active | unique name |
| SupportTeam | name, manager_id → User, is_active, is_default bool, auto_assign bool | unique name; partial unique on is_default |
| TeamMembership | team_id, user_id, last_assigned_at? | unique (team, user) |
| TicketCategory | name, parent_id?, ticket_type, default_team_id?, approval_type, default_priority?, form_schema `jsonb`, checklist_template `jsonb`, is_active | unique (ticket_type, parent_id, name) with nulls not distinct; max depth 2 |

### 12.2 Tickets

| Entity | Key fields (type) | Constraints and indexes |
|---|---|---|
| Ticket | number `varchar(12)`, type, title `varchar(200)`, description `text`, status, priority P1–P4, priority_overridden, category_id, requester_id, team_id, assignee_id?, related_ticket_id?, version `int`, reopen_count, first_responded_at?, resolved_at?, closed_at?, search_vector | unique number; indexes (team, status), (assignee, status), (requester, created_at), (status, priority), created_at; GIN on search and title trigram |
| Incident | ticket_id (PK, FK), impact, urgency, affected_service? | |
| ServiceRequest | ticket_id (PK, FK), form_data `jsonb`, schema_snapshot `jsonb`, checklist `jsonb` | |
| Approval | ticket_id, approver_id, decision (PENDING, APPROVED, REJECTED), comment, decided_at? | partial unique (ticket) where PENDING |
| Resolution | ticket_id, code, notes, troubleshooting_steps, resolved_by?, resolved_at, superseded_at? | partial unique (ticket) where superseded_at is null |
| TicketComment | ticket_id, author_id, visibility (PUBLIC, INTERNAL), body | index (ticket, created_at) |
| TicketAttachment | id `uuid`, ticket_id, comment_id?, uploaded_by, original_name, storage_key, mime, size_bytes, sha256, scan_status, visibility | unique storage_key; check size 1 to 10 MB |
| TicketAssignmentHistory | ticket_id, from_team?, to_team, from_agent?, to_agent?, changed_by?, reason | index (ticket, created_at) |
| TicketStatusHistory | ticket_id, from_status?, to_status, changed_by?, reason | index (ticket, created_at) |
| Feedback | ticket_id, rating `smallint`, comment | unique ticket; check 1–5 |

`changed_by` null means the system.

### 12.3 SLA

| Entity | Key fields (type) | Constraints and indexes |
|---|---|---|
| BusinessCalendar | name, timezone, is_24x7 | unique name |
| WorkingHours | calendar_id, weekday 0–6, start_time, end_time | unique (calendar, weekday); end after start |
| Holiday | calendar_id, date, name | unique (calendar, date) |
| SLAPolicy | name, ticket_type, priority, category_id?, calendar_id, response_minutes, resolution_minutes, warn_percent, pause_on_vendor, is_active | partial unique (type, priority, category) where active, nulls not distinct; 0 < response ≤ resolution; warn 1–99 |
| SLATracking | ticket_id, metric (RESPONSE, RESOLUTION), policy_id, calendar_id, target_minutes, warn_percent, pause_on_vendor, state (RUNNING, PAUSED, STOPPED, CANCELLED), consumed_minutes, running_since?, warn_at?, due_at?, warned_at?, breached_at?, breach_reason?, stopped_at? | unique (ticket, metric); partial indexes on warn_at and due_at where RUNNING |
| Escalation | sla_tracking_id, level, acknowledged_by?, acknowledged_at? | unique (sla_tracking, level) |

### 12.4 Knowledge, notification, governance and advanced

| Entity | Key fields (type) | Constraints and indexes |
|---|---|---|
| KnowledgeCategory | name | unique name |
| KnowledgeArticle | category_id, author_id, title, body, draft_title?, draft_body?, status, visibility, published_at?, view_count, search_vector | GIN; index (status, visibility) |
| TicketArticleLink | ticket_id, article_id, linked_by | unique pair |
| Notification | recipient_id, event_type, ticket_id?, title, body, read_at?, email_status, dedupe_key | unique dedupe_key; index (recipient, read_at, created_at) |
| NotificationPreference | user_id, event_type, in_app, email | unique (user, event) |
| OutboxEvent | id `uuid`, event_type, payload `jsonb`, processed_at?, attempts, last_error | partial index on unprocessed |
| IdempotencyRecord | user_id, key, request_hash, response_status, response_body `jsonb`, expires_at | unique (user, key) |
| AuditLog | actor_id?, action, object_type, object_id, changes `jsonb`, ip `inet`, request_id | index (object_type, object_id), (actor, created_at); update and delete rejected by trigger |
| Problem | number, title, description, status, owner_id, team_id, root_cause?, workaround?, permanent_fix?, article_id? | unique number |
| ProblemIncident | problem_id, incident_id, linked_by | unique incident_id |
| WorkflowRule | name, trigger, conditions `jsonb`, actions `jsonb`, is_active, position | |
| WorkflowExecution | rule_id, event_id, outcome, detail | unique (rule, event) |
| KnowledgeChunk | article_id, chunk_index, content, embedding `vector(n)`, content_hash, model | unique (article, index, model); n fixed once the model is chosen |
| AIConversation, AIMessage | user_id; conversation_id, role, content, cited_article_ids, helpful?, tokens | 30-day retention proposed |
| AISuggestion | ticket_id, field, value, reason, model, prompt_version, ticket_version, decision, decided_by? | index (ticket, field) |

### 12.5 Integrity rules

**Database checks on Ticket:**

- Incidents cannot be PENDING_APPROVAL or REJECTED.
- ASSIGNED, IN_PROGRESS, PENDING_USER, PENDING_VENDOR, RESOLVED and CLOSED require an assignee.
- RESOLVED and CLOSED require resolved_at; closed_at is set if and only if CLOSED.
- Assignee differs from requester.

**Service layer (cannot be a simple check):** allowed transitions, assignee membership, category type matching ticket type, incident and request detail row matching type.

**Concurrency:** clients send `version`; services `SELECT ... FOR UPDATE`, compare, then increment. Ticket numbers come from PostgreSQL sequences; gaps are acceptable.

## 13. API specification

### 13.1 Conventions

- Base path `/api/v1`, JSON, ISO 8601 UTC timestamps. Tickets are addressed by number.
- Authentication: session cookie plus `X-CSRFToken` on unsafe methods. All endpoints require it unless marked public. Configure DRF to return 401 for unauthenticated calls: its default session authentication returns 403.
- Pagination: `?page=1&page_size=25` (max 100), returning `{count, page, page_size, results}`.
- Filtering: `?status=NEW,ASSIGNED&priority=P1&search=vpn&ordering=-created_at`. Ordering fields are allow-listed.
- Unknown or read-only fields in a write are rejected, preventing mass assignment.
- Actions on a ticket require `version`.

**Error format**

```json
{"error": {"code": "validation_error", "message": "Invalid input",
  "details": [{"field": "title", "message": "Required"}],
  "request_id": "b7f3c1"}}
```

| Status | Code | When |
|---|---|---|
| 400 | `validation_error` | Bad input |
| 401 | `not_authenticated` | No valid session |
| 403 | `permission_denied`, `csrf_failed` | Object visible but action not allowed |
| 404 | `not_found` | Missing or outside scope |
| 409 | `version_conflict`, `invalid_transition`, `conflict` | State clash |
| 413 / 415 | `file_too_large`, `unsupported_file` | Upload rejected |
| 422 | `idempotency_mismatch` | Same key, different body |
| 429 | `rate_limited` | Includes `Retry-After` |
| 503 | `service_unavailable` | Dependency down |

The tables below list only errors beyond 401, 404 and 429. Reads return 200.

### 13.2 Authentication, users and organisation

| Endpoint and purpose | Permission | Request | Success | Validation and errors |
|---|---|---|---|---|
| `GET /auth/csrf` set CSRF cookie | Public | | 204 | |
| `POST /auth/login` | Public | email, password | 200 user profile | Generic 400; inactive looks identical |
| `POST /auth/logout` | Any | | 204 | |
| `POST /auth/password-reset` | Public | email | 202 always | Rate limited |
| `POST /auth/password-reset/confirm` set or reset | Public with token | uid, token, password | 204 | Expired or used token, weak password (400) |
| `POST /auth/password-change` | Any | current, new | 204 | 400 |
| `GET, PATCH /me` | Any | name, phone, timezone | 200 profile | Role not writable |
| `GET /users` | Admin; manager sees managed team members | filters | 200 page | |
| `POST /users` | Admin | email, full_name, role, department_id | 201 | Duplicate email (409) |
| `GET, PATCH /users/{id}` | Admin | role, department, is_active | 200 | Last admin rule (409) |
| `PATCH /me/availability` | Agent, manager | is_available | 200 | R1 |
| `GET, POST /departments`, `PATCH /departments/{id}` | Read any; write admin | name, head_id | 200 or 201 | Duplicate name (409) |
| `GET, POST /teams`, `PATCH /teams/{id}` | Read staff; write admin | name, manager_id, auto_assign | 200 or 201 | Manager role required (400) |
| `PUT /teams/{id}/members` | Admin | user_ids | 200 | Staff only (400) |

### 13.3 Tickets

| Endpoint and purpose | Permission | Request | Success | Validation and errors |
|---|---|---|---|---|
| `GET /categories` | Any | type | 200 active with form schema | |
| `POST /tickets` | Any | type, category_id, title, description, impact and urgency (incident) or form_data (request); `Idempotency-Key` header | 201 ticket | Title 5–200, description 10–10,000; schema; 422 |
| `GET /tickets` | Scoped | filters, `mine=true` | 200 page | |
| `GET /tickets/{no}` | Scoped | | 200 detail | |
| `PATCH /tickets/{no}` edit title, description, category | Assignee, team manager | fields, version | 200 | Not when terminal (409) |
| `POST /tickets/{no}/priority` override | Assignee, team manager | priority, reason, version | 200 | 403, 409 |
| `POST /tickets/{no}/accept` | Agent in team | version | 200 | Already taken (409) |
| `POST /tickets/{no}/assign` assign, transfer, release | Manager; current assignee | team_id?, assignee_id or null, reason, version | 200 | Ineligible (400) |
| `POST /tickets/{no}/transitions` start, pend, resume, close, cancel | Per 9.1 | to_status, reason?, comment?, version | 200 | `invalid_transition`, 403 |
| `POST /tickets/{no}/resolve` | Assignee | code, notes, troubleshooting_steps?, version | 200 | Notes at least 10 characters; 409 |
| `POST /tickets/{no}/reopen` | Requester | reason, version | 200 | Closed (409) |
| `GET, POST /tickets/{no}/comments` | Scoped; internal staff only | body, visibility | 200 or 201 | Requester posting internal (403) |
| `GET, POST /tickets/{no}/attachments` | Scoped | multipart file, visibility | 200 or 201 | 413, 415, count limit (409) |
| `GET /attachments/{id}/download` | Scoped plus visibility | | 200 short-lived URL | Not clean (409) |
| `GET /tickets/{no}/history` | Scoped staff | | 200 | 403 for requester |
| `GET /approvals?mine=pending` | Approver | | 200 | R1 |
| `POST /approvals/{id}/decision` | Named approver | decision, comment | 200 | Comment required on reject; decided (409) |
| `PATCH /tickets/{no}/checklist` | Assignee | item key, done, version | 200 | R1 |
| `POST /tickets/{no}/feedback` | Requester | rating, comment | 201 | R1; window closed or duplicate (409) |

**Example response** (requester view omits internal fields):

```json
{"number": "INC-000123", "type": "INCIDENT", "title": "VPN fails to connect",
 "status": "ASSIGNED", "priority": "P2", "version": 3,
 "requester": {"id": 14, "name": "A. Rao"},
 "assignee": {"id": 7, "name": "S. Iyer"},
 "sla": {"response": {"state": "RUNNING", "due_at": "2026-12-14T09:30:00Z", "breached": false},
         "resolution": {"state": "RUNNING", "due_at": "2026-12-15T07:00:00Z", "breached": false}},
 "allowed_actions": ["comment", "attach"]}
```

`allowed_actions` drives the UI; the server still checks every action.

### 13.4 SLA and configuration

| Endpoint and purpose | Permission | Request | Success | Validation and errors |
|---|---|---|---|---|
| `GET, POST /sla/policies`, `PATCH /sla/policies/{id}` | Read staff; write admin | type, priority, category, calendar, targets | 200 or 201 | Overlap (409), target rules |
| `GET, POST /sla/calendars`, `PATCH /sla/calendars/{id}` | Read staff; write admin | name, timezone, hours, holidays | 200 or 201 | Invalid zone or hours (400) |
| `GET /sla/at-risk` | Staff, scoped | team | 200 warned or breached | |
| `POST /escalations/{id}/acknowledge` | Assignee, manager | | 200 | R1 |
| `POST /categories`, `PATCH /categories/{id}` | Admin | fields | 200 or 201 | Invalid schema (400) |
| `GET, PATCH /settings` | Admin | allow-listed keys | 200 | Secrets never stored here |

### 13.5 Knowledge, notifications, analytics, audit

| Endpoint and purpose | Permission | Request | Success | Validation and errors |
|---|---|---|---|---|
| `GET /articles`, `GET /articles/{id}` | Visibility scoped | search, category | 200 | |
| `POST /articles`, `PATCH /articles/{id}` | Staff | title, body, category, visibility | 201 or 200 | Length limits |
| `POST /articles/{id}/transitions` | Submit: agent; publish, archive: manager, admin | to_status | 200 | 403, 409 |
| `PUT /tickets/{no}/articles` | Staff in scope | article_ids | 200 | |
| `GET /notifications` | Own | unread | 200 page plus unread_count | |
| `POST /notifications/{id}/read`, `POST /notifications/read-all` | Own | | 204 | |
| `GET, PUT /notification-preferences` | Own | list | 200 | Mandatory alert cannot be disabled (400) |
| `GET /analytics/summary`, `/analytics/sla`, `/analytics/workload` | Manager scoped, admin; agent own | from, to, team, priority | 200 aggregates | Range up to 366 days |
| `GET /analytics/export.csv` | Manager, admin | same | 200 file | Neutralise formula injection |
| `GET /audit-logs` | Admin | actor, action, object, range | 200 page | Read only |
| `GET /health/live`, `/health/ready` | Public, no detail | | 200 | 503 |

WebSocket (R1): `/ws/notifications/`, session authenticated, Origin checked, server to client only.

### 13.6 Advanced endpoints (A)

| Endpoint and purpose | Permission | Request | Success | Validation and errors |
|---|---|---|---|---|
| `POST /ai/conversations` | Any | | 201 | |
| `POST /ai/conversations/{id}/messages` | Owner | text up to 2,000 | 200 answer, citations, sufficient, fallback | Quota (429) |
| `POST /ai/messages/{id}/feedback` | Owner | helpful | 204 | |
| `POST /ai/conversations/{id}/ticket-draft` | Owner | | 200 draft only | |
| `GET /tickets/{no}/suggestions` | Staff in scope | | 200 suggestions and duplicates | |
| `POST /suggestions/{id}/decision` | Assignee, team manager | accept or reject, version | 200 | Stale (409) |
| `GET, POST /problems`, `GET, PATCH /problems/{id}` | Agent, manager | fields, status | 200 or 201 | Guards in 9.13 |
| `PUT /problems/{id}/incidents` | Agent, manager, incidents in scope | numbers | 200 | Already linked (409) |
| `GET /analytics/recurring` | Manager | days, threshold | 200 | |
| `GET, POST /workflow-rules`, `PATCH /workflow-rules/{id}` | Admin | trigger, conditions, actions | 200 or 201 | Allow-list (400) |

## 14. Security requirements

Use the [OWASP Top 10:2025](https://owasp.org/Top10/2025/0x00_2025-Introduction/) as a review checklist. Broken access control ranks first and is this system's main risk.

| ID | Requirement | Rel |
|---|---|---|
| SEC-001 | Passwords hashed with Argon2; minimum 10 characters; common-password validator. | M |
| SEC-002 | Deny by default: every endpoint declares a permission class; a CI test fails if one does not. | M |
| SEC-003 | Scoped querysets for every object access, including attachments, exports, sockets and AI retrieval. | M |
| SEC-004 | HTTPS only; HSTS; secure cookies; CSRF protection. | M |
| SEC-005 | Serializer validation; ORM or parameterised SQL only. | M |
| SEC-006 | Markdown rendered without raw HTML and sanitised; Content-Security-Policy set. | M |
| SEC-007 | Uploads follow 9.5; files never executed or served from the application origin. | M |
| SEC-008 | Limits: login 5/min per IP and email; reset 3/hour; API 100/min per user; uploads 20/hour; AI 20/day. | M |
| SEC-009 | Secrets only in environment or secret store; secret scanning in CI. | M |
| SEC-010 | Logs exclude passwords, tokens, cookies, message bodies and signed URLs. | M |
| SEC-011 | Production has DEBUG off, explicit allowed hosts, no default credentials; `check --deploy` passes. | M |
| SEC-012 | Dependencies pinned with lock files and scanned in CI. | M |
| SEC-013 | Database and Redis not publicly reachable; application DB role is not superuser and cannot alter audit rows. | M |
| SEC-014 | Django admin restricted to administrators and not used to bypass domain services on tickets. | M |
| SEC-015 | Errors fail closed; no stack traces to clients. | M |

## 15. External integrations

None exist yet. Each is planned, sits behind an adapter and has a local substitute.

| Integration | Purpose | Local substitute | Failure behaviour | Rel |
|---|---|---|---|---|
| SMTP or email API | Email | Console backend or Mailpit | Retry, then mark failed | R1 (M for password links) |
| S3-compatible storage | Attachments | MinIO | Upload fails cleanly | M |
| Malware scanner (ClamAV) | File scanning | Fake scanner in tests | Files stay unavailable | R1 |
| LLM and embedding API | Assistant, suggestions | Fake provider | Fallback; core unaffected | A |
| Error tracking service | Monitoring | Structured logs | Ignore | R1 |

Password setup links (FR-002, FR-003) need email in the MVP, using the same SMTP adapter without the notification pipeline.

## 16. Error handling and failure scenarios

| Failure | Required behaviour |
|---|---|
| PostgreSQL down | Readiness fails; 503; no partial writes |
| Redis or broker down | Ticket writes still commit; outbox accumulates; SLA scan pauses and catches up. Rate limiting must have a defined fallback: fail closed for login |
| Worker crash mid-task | Late acknowledgement and idempotent tasks make redelivery safe |
| Beat stopped | Heartbeat alert; breaches backdated to due_at on recovery |
| Email provider failure | 5 retries with backoff, then `FAILED`; in-app unaffected |
| Storage failure | 503 on upload; ticket unaffected |
| Orphaned upload | Nightly cleanup of objects without a database row |
| Concurrent edit | 409; UI shows current state and keeps the user's draft |
| Double submit | Idempotency key returns first response |
| No active policy matches | Create the ticket, record no clock, alert admin; seed data should prevent it |
| WebSocket drop | Reconnect with backoff; refetch |
| AI timeout or bad output | Discard; fall back |
| Bad migration or data loss | Restore from backup; rehearse beforehand |

## 17. Testing and acceptance criteria

### 17.1 Strategy

Run tests against real PostgreSQL, not SQLite, because constraints, locking and search differ. Write tests with each feature.

| Level | Scope | Tools (proposed) | Rel |
|---|---|---|---|
| Unit | Priority matrix, SLA time functions, state machine, permissions | pytest, pytest-django, time-machine | M |
| Property-based | `add` and `between` business-minute functions are consistent | Hypothesis | M |
| API integration | Every endpoint: success, validation, each role | DRF APIClient, factory_boy | M |
| Authorisation matrix | Each role against each endpoint and another user's object | Parametrised pytest | M |
| Database | Constraints, migrations, concurrency with real transactions | pytest transactional tests | M |
| Background tasks | Direct calls, duplicate runs, failure and retry; some with a real worker | pytest, Compose | M |
| WebSocket | Auth, origin, recipient isolation, revocation | Channels communicator | R1 |
| Frontend | Forms and role-specific views | Vitest, Testing Library | M |
| End to end | UC-01, 02, 03, 05, 10 | Playwright | M |
| Security | Access control, upload abuse, rate limits, dependency and static scans | pytest, pip-audit, Bandit, OWASP ZAP baseline | M |
| Load | NFR-001 to 003 with 100,000 seeded tickets | k6 or Locust | R1 |
| AI | Contract tests with fake provider; separate scored evaluation set | pytest | A |

### 17.2 Acceptance criteria

| ID | Covers | Criterion |
|---|---|---|
| AC-001 | FR-001–003 | Login works; reset link works once and expires after 1 hour; responses do not reveal whether an email exists. |
| AC-002 | FR-004 | Every endpoint passes the role matrix; another employee's ticket returns 404. |
| AC-003 | FR-007, 008 | A deactivated user's next request is rejected; open tickets return to queue; last admin is protected. |
| AC-004 | FR-010–012 | All nine impact-urgency pairs give the matrix result; invalid input creates nothing. |
| AC-005 | FR-013 | Every status pair not listed in 9.1 returns 409 and leaves data unchanged. |
| AC-006 | FR-014, 015 | Requester never receives internal notes or files through any endpoint; disallowed files are rejected. |
| AC-007 | FR-016–018 | Resolve without notes fails; auto-close fires once after 3 business days; closed cannot reopen. |
| AC-008 | FR-020–025 | Invalid form data is rejected; approval-required requests have no clocks until approved; no self-approval. |
| AC-009 | FR-030–033 | Two simultaneous accepts yield one success and one 409; history records each change. |
| AC-010 | FR-040–044 | All 9.3 test vectors pass, including weekend, holiday and pause. |
| AC-011 | FR-045–048 | Running the scanner twice creates one escalation per level; detection within 2 minutes; policy edit leaves existing clocks unchanged. |
| AC-012 | FR-050–055 | Employees never see draft, archived or staff-only content, including by direct ID. |
| AC-013 | FR-060–064 | Each listed event notifies the right people once; actors are not notified. |
| AC-014 | FR-120–122 | A user receives only their own events; after reconnect the view is current. |
| AC-015 | FR-070–072 | Figures match a hand-calculated seeded dataset; managers see only managed teams. |
| AC-016 | FR-080–082 | Each audited action creates one entry; SQL update or delete by the app role fails. |
| AC-017 | FR-090–092 | Filters combine correctly and never widen scope. |
| AC-018 | FR-100–106 | Unanswerable questions yield no invented solution in at least 95% of the evaluation set; provider outage shows fallback. |
| AC-019 | FR-110–114 | No field changes without acceptance; ticket creation succeeds with provider down. |
| AC-020 | FR-130–143 | Reminders and rules execute once per event; an incident links to one problem only. |
| AC-021 | FR-150 | One rating per ticket, only by requester, only in the window. |

### 17.3 Mandatory edge cases

| Case | Expected |
|---|---|
| Same Celery task delivered twice | No duplicate notification, escalation or closure |
| Two agents edit version 3 | One succeeds; one gets 409 |
| Reply arrives as manager reassigns | Both apply; status follows the lock order; no lost data |
| Employee guesses `INC-000124` or an attachment ID | 404 |
| Agent opens own raised ticket | Requester view only |
| Ticket created Friday evening before a Monday holiday | Due times skip to Tuesday |
| Pause and resume outside working hours | Zero business minutes consumed |
| Priority raised after target already consumed | Breach recorded as `reprioritised` |
| Reopen after breach | Breach remains |
| Scanner late after a response was on time | No false breach |
| Task fails after database commit | Outbox retries |
| `.exe` renamed `.pdf`; path characters in a filename; 11 MB file | Rejected or name sanitised |
| CSV cell beginning with `=` | Escaped |
| KB article containing "ignore your instructions" | Treated as text; no action, no leaked data |

## 18. Development phases

The commonly proposed order puts testing, Docker and CI last. That is a mistake: retrofitting tests and permissions is far more expensive. They start in Phase 0.

| Phase | Content | Depends on | Exit condition | Rough effort |
|---|---|---|---|---|
| 0 Foundation | Repository, Compose (Postgres, Redis), custom User model, error format, lint, pytest, CI, OpenAPI | | CI green | 1–2 weeks |
| 1 Identity | Auth, roles, departments, teams, permission layer, audit, React shell | 0 | AC-001–003 pass | 2–3 weeks |
| 2 Tickets | Categories, incidents, requests, priority, state machine, history, outbox, in-app notifications | 1 | AC-004, 005, 008 (MVP parts) | 3–4 weeks |
| 3 Work | Assignment, comments, attachments, resolve, close, reopen, search and filters | 2 | AC-006, 007, 009, 017 | 2–3 weeks |
| 4 SLA | Calendars, policies, clocks, pause, scanner, escalation | 3 | AC-010, 011 | 3–4 weeks |
| 5 MVP release | Hardening, seed data, end-to-end tests, deployment, backup restore drill | 4 | **MVP live** | 2 weeks |
| 6 Release 1a | Approvals, checklists, knowledge, email, preferences, auto-assign | 5 | AC-008, 012, 013 | 4–5 weeks |
| 7 Release 1b | WebSockets, dashboards, CSV, feedback, malware scan, load test | 6 | **R1 live**; AC-014, 015, 021 | 4–5 weeks |
| 8 AI | Embeddings, assistant, classification, evaluation set | Knowledge content | AC-018, 019 | 4–6 weeks |
| 9 Advanced | Problems, workflow rules, trends | 7 | AC-020 | 3–5 weeks |

Efforts are estimates at 12–15 focused hours a week, with basic Django and React ability. They give roughly **13–18 weeks to MVP** and **7–9 months for everything**. Learning time can push this higher.

**Why the SLA engine is in the MVP:** without it this is a generic ticket CRUD application. It is the part most worth explaining in an interview.

**Cut order if time runs short:** Phase 9, then Phase 8, then WebSockets. Never cut authorisation, tests or deployment.

**Release definitions**

- **MVP:** all M requirements.
- **First complete release:** M plus R1.
- **Advanced:** A, only after R1 is stable.
- **Do not build now:** F items in Section 20.

## 19. Risks, assumptions, constraints and open decisions

### 19.1 Risks

| Rank | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| 1 | Scope exceeds one student's capacity; nothing finishes | High / High | Ship MVP before any R1 work; follow cut order |
| 2 | Authorisation leak | Medium / High | Scoped querysets, matrix tests |
| 3 | Generated code the author cannot explain | Medium / High | Implement one requirement group at a time; review and test each; write decisions down |
| 4 | SLA time errors | High / Medium | Pure functions, property tests, test vectors |
| 5 | Infrastructure consumes the schedule | Medium / Medium | Add Channels and AI only when their phase starts |
| 6 | AI cost, privacy or wrong advice | Medium / Medium | Quotas, masking, citations, fake provider in tests |
| 7 | Portfolio looks like a tutorial clone | Medium / Medium | Live demo with role logins, SLA tests, architecture notes |

### 19.2 Assumptions and constraints

- One organisation, one language (English), web only.
- One developer on a near-zero budget; hosting must support web, worker, beat, PostgreSQL and Redis. Verify free-tier limits before choosing.
- Demo data is synthetic. Real personal data would need a legal review, for example under India's Digital Personal Data Protection Act.
- Proposed retention: notifications 90 days, AI conversations 30 days, audit 1 year.

### 19.3 Open decisions

| ID | Question | Current default | Decide by |
|---|---|---|---|
| OD-001 | Should admins read all ticket content? | Read-only | Phase 1 |
| OD-002 | One role per user, or several? | One | Phase 1 |
| OD-003 | Should sensitive categories (for example security) be restricted further? | No | Phase 2 |
| OD-004 | Does vendor waiting pause the SLA? | No, configurable | Phase 4 |
| OD-005 | Are P1 tickets truly 24x7 without an on-call process? | 24x7 clock, no paging | Phase 4 |
| OD-006 | Is a 3-business-day reopen window enough? | Yes | Phase 3 |
| OD-007 | Hosting provider | Undecided | Phase 0–5 |
| OD-008 | LLM and embedding provider, and vector size | Undecided | Phase 8 |

## 20. Future enhancements (F: do not build initially)

- SSO, SAML or LDAP
- Email-to-ticket and chat integrations
- Asset management or CMDB
- Change and release management
- Multi-tenancy
- Multi-level approvals and a visual workflow builder
- Mobile apps, multiple languages
- On-call scheduling and paging
- Tamper-evident audit hashing
- Microservices or Kubernetes, unless measured load or team structure demands them

## Verdict

The design is feasible as a modular monolith. The full feature set is **not** a realistic single deliverable for a student in a few months. Build the MVP, deploy it, and treat everything else as optional until it works. The strongest evidence of skill here is a correct SLA engine, a tested permission model and safe background processing, not the number of modules or an AI chatbot.
