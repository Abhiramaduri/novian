# ITSM Platform — Entities & Fields by Django Application

Source: [ITSM_Platform_SRS.md](./ITSM_Platform_SRS.md) (Sections 9, 11.1, 12, 13, and 18).  
Release tags: **M** = MVP, **R1** = First complete release, **A** = Advanced enhancement.

## Global Database Conventions (Section 12)

- **Primary Keys:** `bigint` identity unless stated otherwise (e.g., `uuid` on `TicketAttachment` and `OutboxEvent`; `ticket_id` PK+FK on `Incident` and `ServiceRequest`).
- **Timestamps:** `timestamptz` stored in UTC.
- **Standard Audit Columns:** `created_at` and `updated_at` on mutable tables (`created_at` on append-only/history tables).
- **Foreign Keys:** `ON DELETE PROTECT`.
- **Soft Deletion:** Tickets and users are never hard-deleted.
- **Enumerations:** Stored as `varchar` with `CHECK` constraints.
- **Cross-App Boundary Rule (Section 11.1):** Apps call each other's `services.py` or react to outbox events; apps never write directly to another app's tables.

---

## 1. `core`
*Base models, errors, pagination, outbox, idempotency.*

### `OutboxEvent` (**M**)
| Field | Type / Notes |
|---|---|
| `id` | `uuid` (PK) |
| `event_type` | `varchar` |
| `payload` | `jsonb` |
| `processed_at` | `timestamptz` (nullable) |
| `attempts` | `int` |
| `last_error` | `text` / `varchar` |

- **Constraints & Indexes:** Partial index on unprocessed rows (`processed_at IS NULL`).

### `IdempotencyRecord` (**M**)
| Field | Type / Notes |
|---|---|
| `user_id` | FK → `accounts.User` |
| `key` | `varchar` |
| `request_hash` | `varchar` |
| `response_status` | `int` |
| `response_body` | `jsonb` |
| `expires_at` | `timestamptz` |

- **Constraints & Indexes:** Unique `(user_id, key)`.

> **Notes:** `core` also provides abstract base models (e.g., `created_at` / `updated_at` mixins) and handles `/health/live`, `/health/ready`, and allow-listed `/settings` (Section 13.4–13.5).

---

## 2. `accounts`
*Users, departments, teams, auth, permission policies.*

### `User` (**M**, availability **R1**)
| Field | Type / Notes |
|---|---|
| `email` | `citext` (unique) |
| `full_name` | `varchar` |
| `password` | `varchar` (Argon2 hash) |
| `role` | `varchar` (`Employee`, `IT Support Agent`, `IT Manager`, `System Administrator`) |
| `department_id` | FK → `accounts.Department` |
| `job_title` | `varchar` |
| `phone` | `varchar` (nullable) |
| `timezone` | `varchar` |
| `is_active` | `bool` |
| `is_available` | `bool` (**R1** — used by auto-assignment) |
| `last_login` | `timestamptz` (nullable) |

- **Constraints & Indexes:** Unique `email`; index `(role, is_active)`.

### `Department` (**M**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` (unique) |
| `head_id` | FK → `accounts.User` (nullable) |
| `is_active` | `bool` |

- **Constraints & Indexes:** Unique `name`.

### `SupportTeam` (**M**, auto-assign **R1**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` (unique) |
| `manager_id` | FK → `accounts.User` |
| `is_active` | `bool` |
| `is_default` | `bool` (fallback Service Desk team; cannot be deleted) |
| `auto_assign` | `bool` (**R1** — least-loaded auto-assignment toggle) |

- **Constraints & Indexes:** Unique `name`; partial unique on `is_default` (where `is_default = true`).

### `TeamMembership` (**M**, `last_assigned_at` **R1**)
| Field | Type / Notes |
|---|---|
| `team_id` | FK → `accounts.SupportTeam` |
| `user_id` | FK → `accounts.User` |
| `last_assigned_at` | `timestamptz` (nullable, **R1** — tie-breaker for least-loaded assignment) |

- **Constraints & Indexes:** Unique `(team_id, user_id)`.

---

## 3. `tickets`
*Tickets, incidents, service requests, categories, lifecycle, comments, attachments, assignment, feedback.*

### `TicketCategory` (**M**; approvals/checklists **R1**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` |
| `parent_id` | Self-FK → `tickets.TicketCategory` (nullable; max depth 2) |
| `ticket_type` | `varchar` (`INCIDENT`, `SERVICE_REQUEST`) |
| `default_team_id` | FK → `accounts.SupportTeam` (nullable) |
| `approval_type` | `varchar` (**R1** — none, department head, or fulfilment team manager) |
| `default_priority` | `varchar` (nullable; `P1`–`P4`) |
| `form_schema` | `jsonb` (service request dynamic field definitions) |
| `checklist_template` | `jsonb` (**R1** — default fulfilment checklist items) |
| `is_active` | `bool` |

- **Constraints & Indexes:** Unique `(ticket_type, parent_id, name)` with `NULLS NOT DISTINCT`; max depth 2.

### `Ticket` (**M**)
| Field | Type / Notes |
|---|---|
| `number` | `varchar(12)` (unique, e.g., `INC-000123`, `REQ-000123` via PostgreSQL sequences) |
| `type` | `varchar` (`INCIDENT`, `SERVICE_REQUEST`) |
| `title` | `varchar(200)` |
| `description` | `text` |
| `status` | `varchar` (`NEW`, `PENDING_APPROVAL`, `ASSIGNED`, `IN_PROGRESS`, `PENDING_USER`, `PENDING_VENDOR`, `RESOLVED`, `CLOSED`, `REJECTED`, `CANCELLED`) |
| `priority` | `varchar` (`P1`–`P4`) |
| `priority_overridden` | `bool` |
| `category_id` | FK → `tickets.TicketCategory` |
| `requester_id` | FK → `accounts.User` |
| `team_id` | FK → `accounts.SupportTeam` |
| `assignee_id` | FK → `accounts.User` (nullable) |
| `related_ticket_id` | Self-FK → `tickets.Ticket` (nullable — linked follow-up after closure) |
| `version` | `int` (optimistic locking) |
| `reopen_count` | `int` |
| `first_responded_at` | `timestamptz` (nullable) |
| `resolved_at` | `timestamptz` (nullable) |
| `closed_at` | `timestamptz` (nullable) |
| `search_vector` | `tsvector` |

- **Constraints & Indexes:**
  - Unique `number`.
  - Indexes: `(team_id, status)`, `(assignee_id, status)`, `(requester_id, created_at)`, `(status, priority)`, `created_at`.
  - GIN indexes on `search_vector` and `title` trigram (`pg_trgm`).
  - **DB `CHECK` constraints (Section 12.5):**
    - Incidents cannot be `PENDING_APPROVAL` or `REJECTED`.
    - `ASSIGNED`, `IN_PROGRESS`, `PENDING_USER`, `PENDING_VENDOR`, `RESOLVED`, and `CLOSED` require `assignee_id IS NOT NULL`.
    - `RESOLVED` and `CLOSED` require `resolved_at IS NOT NULL`.
    - `closed_at IS NOT NULL` if and only if `status = 'CLOSED'`.
    - `assignee_id <> requester_id`.

### `Incident` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | `bigint` (PK, 1:1 FK → `tickets.Ticket`) |
| `impact` | `varchar` (`High`, `Medium`, `Low`) |
| `urgency` | `varchar` (`High`, `Medium`, `Low`) |
| `affected_service` | `varchar` (nullable) |

### `ServiceRequest` (**M**; checklist **R1**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | `bigint` (PK, 1:1 FK → `tickets.Ticket`) |
| `form_data` | `jsonb` |
| `schema_snapshot` | `jsonb` |
| `checklist` | `jsonb` (**R1**) |

### `Approval` (**R1**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `approver_id` | FK → `accounts.User` |
| `decision` | `varchar` (`PENDING`, `APPROVED`, `REJECTED`) |
| `comment` | `text` (required on `REJECTED`) |
| `decided_at` | `timestamptz` (nullable) |

- **Constraints & Indexes:** Partial unique `(ticket_id)` where `decision = 'PENDING'`.

### `Resolution` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `code` | `varchar` (`FIXED`, `WORKAROUND`, `FULFILLED`, `NOT_REPRODUCIBLE`, `DUPLICATE`, `NO_RESPONSE`) |
| `notes` | `text` (min 10 chars) |
| `troubleshooting_steps` | `text` (optional) |
| `resolved_by` | FK → `accounts.User` (nullable) |
| `resolved_at` | `timestamptz` |
| `superseded_at` | `timestamptz` (nullable — set when ticket is reopened) |

- **Constraints & Indexes:** Partial unique `(ticket_id)` where `superseded_at IS NULL`.

### `TicketComment` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `author_id` | FK → `accounts.User` |
| `visibility` | `varchar` (`PUBLIC`, `INTERNAL`) |
| `body` | `text` (immutable after posting) |

- **Constraints & Indexes:** Index `(ticket_id, created_at)`.

### `TicketAttachment` (**M**; ClamAV scanning **R1**)
| Field | Type / Notes |
|---|---|
| `id` | `uuid` (PK) |
| `ticket_id` | FK → `tickets.Ticket` |
| `comment_id` | FK → `tickets.TicketComment` (nullable) |
| `uploaded_by` | FK → `accounts.User` |
| `original_name` | `varchar` |
| `storage_key` | `varchar` (unique) |
| `mime` | `varchar` |
| `size_bytes` | `bigint` / `int` |
| `sha256` | `varchar` |
| `scan_status` | `varchar` (`SKIPPED` in **M**; ClamAV `CLEAN` etc. in **R1**) |
| `visibility` | `varchar` (`PUBLIC`, `INTERNAL`) |

- **Constraints & Indexes:** Unique `storage_key`; `CHECK` size between 1 byte and 10 MB; max 10 attachments per ticket.

### `TicketAssignmentHistory` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `from_team` | FK → `accounts.SupportTeam` (nullable) |
| `to_team` | FK → `accounts.SupportTeam` |
| `from_agent` | FK → `accounts.User` (nullable) |
| `to_agent` | FK → `accounts.User` (nullable) |
| `changed_by` | FK → `accounts.User` (nullable — `NULL` means system) |
| `reason` | `text` / `varchar` |

- **Constraints & Indexes:** Index `(ticket_id, created_at)`.

### `TicketStatusHistory` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `from_status` | `varchar` (nullable on initial creation) |
| `to_status` | `varchar` |
| `changed_by` | FK → `accounts.User` (nullable — `NULL` means system) |
| `reason` | `text` / `varchar` |

- **Constraints & Indexes:** Index `(ticket_id, created_at)`.

### `Feedback` (**R1**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | 1:1 FK → `tickets.Ticket` (unique) |
| `rating` | `smallint` |
| `comment` | `text` (optional) |

- **Constraints & Indexes:** Unique `ticket_id`; `CHECK` `rating` between 1 and 5.

---

## 4. `sla`
*Calendars, policies, clocks, escalation.*

### `BusinessCalendar` (**M**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` (unique) |
| `timezone` | `varchar` (e.g., `Asia/Kolkata`) |
| `is_24x7` | `bool` |

- **Constraints & Indexes:** Unique `name`.

### `WorkingHours` (**M**)
| Field | Type / Notes |
|---|---|
| `calendar_id` | FK → `sla.BusinessCalendar` |
| `weekday` | `smallint` (`0`–`6`) |
| `start_time` | `time` |
| `end_time` | `time` |

- **Constraints & Indexes:** Unique `(calendar_id, weekday)`; `CHECK (end_time > start_time)`.

### `Holiday` (**M**)
| Field | Type / Notes |
|---|---|
| `calendar_id` | FK → `sla.BusinessCalendar` |
| `date` | `date` |
| `name` | `varchar` |

- **Constraints & Indexes:** Unique `(calendar_id, date)`.

### `SLAPolicy` (**M**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` |
| `ticket_type` | `varchar` (`INCIDENT`, `SERVICE_REQUEST`) |
| `priority` | `varchar` (`P1`–`P4`) |
| `category_id` | FK → `tickets.TicketCategory` (nullable) |
| `calendar_id` | FK → `sla.BusinessCalendar` |
| `response_minutes` | `int` |
| `resolution_minutes` | `int` |
| `warn_percent` | `smallint` (default 75) |
| `pause_on_vendor` | `bool` (default false) |
| `is_active` | `bool` |

- **Constraints & Indexes:** Partial unique `(ticket_type, priority, category_id)` where `is_active = true` with `NULLS NOT DISTINCT`; `CHECK (0 < response_minutes AND response_minutes <= resolution_minutes)`; `CHECK (warn_percent BETWEEN 1 AND 99)`.

### `SLATracking` (**M**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `metric` | `varchar` (`RESPONSE`, `RESOLUTION`) |
| `policy_id` | FK → `sla.SLAPolicy` |
| `calendar_id` | FK → `sla.BusinessCalendar` |
| `target_minutes` | `int` (copied from policy at creation) |
| `warn_percent` | `smallint` (copied from policy) |
| `pause_on_vendor` | `bool` (copied from policy) |
| `state` | `varchar` (`RUNNING`, `PAUSED`, `STOPPED`, `CANCELLED`) |
| `consumed_minutes` | `int` |
| `running_since` | `timestamptz` (nullable) |
| `warn_at` | `timestamptz` (nullable) |
| `due_at` | `timestamptz` (nullable) |
| `warned_at` | `timestamptz` (nullable) |
| `breached_at` | `timestamptz` (nullable) |
| `breach_reason` | `varchar` (nullable, e.g., `reprioritised`) |
| `stopped_at` | `timestamptz` (nullable) |

- **Constraints & Indexes:** Unique `(ticket_id, metric)`; partial indexes on `warn_at` and `due_at` where `state = 'RUNNING'`.

### `Escalation` (**M**, acknowledgement **R1**)
| Field | Type / Notes |
|---|---|
| `sla_tracking_id` | FK → `sla.SLATracking` |
| `level` | `smallint` (`1` = warning threshold, `2` = breach) |
| `acknowledged_by` | FK → `accounts.User` (nullable, **R1**) |
| `acknowledged_at` | `timestamptz` (nullable, **R1**) |

- **Constraints & Indexes:** Unique `(sla_tracking_id, level)`.

---

## 5. `knowledge`
*Articles, search, chunks (**R1**; `KnowledgeChunk` in **A**).*

### `KnowledgeCategory` (**R1**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` (unique) |

- **Constraints & Indexes:** Unique `name`.

### `KnowledgeArticle` (**R1**)
| Field | Type / Notes |
|---|---|
| `category_id` | FK → `knowledge.KnowledgeCategory` |
| `author_id` | FK → `accounts.User` |
| `title` | `varchar` (live published title) |
| `body` | `text` (live published Markdown) |
| `draft_title` | `varchar` (nullable — separate draft while published version stays live) |
| `draft_body` | `text` (nullable) |
| `status` | `varchar` (`Draft`, `In Review`, `Published`, `Archived`) |
| `visibility` | `varchar` (`All Employees`, `Staff Only`) |
| `published_at` | `timestamptz` (nullable) |
| `view_count` | `int` |
| `search_vector` | `tsvector` |

- **Constraints & Indexes:** GIN index on `search_vector`; index `(status, visibility)`.

### `TicketArticleLink` (**R1**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `article_id` | FK → `knowledge.KnowledgeArticle` |
| `linked_by` | FK → `accounts.User` |

- **Constraints & Indexes:** Unique `(ticket_id, article_id)`.

### `KnowledgeChunk` (**A** — AI RAG embeddings)
| Field | Type / Notes |
|---|---|
| `article_id` | FK → `knowledge.KnowledgeArticle` |
| `chunk_index` | `int` |
| `content` | `text` |
| `embedding` | `vector(n)` (`pgvector`, `n` fixed once embedding model is chosen) |
| `content_hash` | `varchar` |
| `model` | `varchar` |

- **Constraints & Indexes:** Unique `(article_id, chunk_index, model)`.

---

## 6. `notifications`
*Notifications, preferences, email, WebSocket.*

### `Notification` (**M** in-app; email status **R1**)
| Field | Type / Notes |
|---|---|
| `recipient_id` | FK → `accounts.User` |
| `event_type` | `varchar` |
| `ticket_id` | FK → `tickets.Ticket` (nullable) |
| `title` | `varchar` |
| `body` | `text` |
| `read_at` | `timestamptz` (nullable) |
| `email_status` | `varchar` (**R1** — e.g., pending, sent, `FAILED`) |
| `dedupe_key` | `varchar` (unique: event + recipient) |

- **Constraints & Indexes:** Unique `dedupe_key`; index `(recipient_id, read_at, created_at)`. (90-day proposed retention.)

### `NotificationPreference` (**R1**)
| Field | Type / Notes |
|---|---|
| `user_id` | FK → `accounts.User` |
| `event_type` | `varchar` |
| `in_app` | `bool` |
| `email` | `bool` |

- **Constraints & Indexes:** Unique `(user_id, event_type)`. (In-app SLA breach alerts cannot be disabled.)

---

## 7. `analytics`
*Read-only queries (**R1**; recurring-incident & trends **A**).*

- **Owned Entities:** **None.**
- Per Section 11.1, `analytics` contains only read-only selector queries (`selectors.py`) aggregating over `tickets`, `sla`, `accounts`, and `problems` (volume, backlog, response/resolution metrics, SLA compliance, open breaches, agent workload, CSV export, and recurring-incident / trend queries).

---

## 8. `audit`
*Append-only log.*

### `AuditLog` (**M**; admin viewer **R1**)
| Field | Type / Notes |
|---|---|
| `actor_id` | FK → `accounts.User` (nullable) |
| `action` | `varchar` |
| `object_type` | `varchar` |
| `object_id` | `varchar` / `bigint` |
| `changes` | `jsonb` (before/after values; never passwords, tokens, or full comment bodies) |
| `ip` | `inet` |
| `request_id` | `varchar` |

- **Constraints & Indexes:** Indexes `(object_type, object_id)` and `(actor_id, created_at)`; database trigger rejects `UPDATE` and `DELETE`. (1-year proposed retention.)

---

## 9. `problems`
*Advanced module (**A**) — problem management & known errors.*

### `Problem` (**A**)
| Field | Type / Notes |
|---|---|
| `number` | `varchar` (unique) |
| `title` | `varchar` |
| `description` | `text` |
| `status` | `varchar` (`OPEN`, `INVESTIGATING`, `KNOWN_ERROR`, `RESOLVED`, `CLOSED`) |
| `owner_id` | FK → `accounts.User` |
| `team_id` | FK → `accounts.SupportTeam` |
| `root_cause` | `text` (nullable — required for `KNOWN_ERROR`) |
| `workaround` | `text` (nullable — required for `KNOWN_ERROR`) |
| `permanent_fix` | `text` (nullable — required for `RESOLVED`) |
| `article_id` | FK → `knowledge.KnowledgeArticle` (nullable — draft KB from known error) |

- **Constraints & Indexes:** Unique `number`.

### `ProblemIncident` (**A**)
| Field | Type / Notes |
|---|---|
| `problem_id` | FK → `problems.Problem` |
| `incident_id` | FK → `tickets.Incident` (unique) |
| `linked_by` | FK → `accounts.User` |

- **Constraints & Indexes:** Unique `incident_id` (each incident can link to at most one problem).

---

## 10. `automation`
*Advanced module (**A**) — admin-configured workflow rules.*

### `WorkflowRule` (**A**)
| Field | Type / Notes |
|---|---|
| `name` | `varchar` |
| `trigger` | `varchar` (created, status changed, SLA warned, SLA breached) |
| `conditions` | `jsonb` (fixed field list with `eq`, `ne`, `in`) |
| `actions` | `jsonb` (whitelisted: `notify_role`, `set_team`, `add_internal_note`) |
| `is_active` | `bool` |
| `position` | `int` |

### `WorkflowExecution` (**A**)
| Field | Type / Notes |
|---|---|
| `rule_id` | FK → `automation.WorkflowRule` |
| `event_id` | `uuid` / FK → `core.OutboxEvent` |
| `outcome` | `varchar` |
| `detail` | `text` / `jsonb` |

- **Constraints & Indexes:** Unique `(rule_id, event_id)`.

---

## 11. `ai`
*Advanced module (**A**) — RAG support assistant & triage classification.*

### `AIConversation` (**A**)
| Field | Type / Notes |
|---|---|
| `user_id` | FK → `accounts.User` |

- **Retention:** 30-day retention proposed.

### `AIMessage` (**A**)
| Field | Type / Notes |
|---|---|
| `conversation_id` | FK → `ai.AIConversation` |
| `role` | `varchar` |
| `content` | `text` |
| `cited_article_ids` | `jsonb` / array |
| `helpful` | `bool` (nullable) |
| `tokens` | `int` |

- **Retention:** 30-day retention proposed.

### `AISuggestion` (**A**)
| Field | Type / Notes |
|---|---|
| `ticket_id` | FK → `tickets.Ticket` |
| `field` | `varchar` (`category`, `impact`, `urgency`, `team`) |
| `value` | `varchar` |
| `reason` | `text` |
| `model` | `varchar` |
| `prompt_version` | `varchar` |
| `ticket_version` | `int` |
| `decision` | `varchar` (accept / reject / pending / stale) |
| `decided_by` | FK → `accounts.User` (nullable) |

- **Constraints & Indexes:** Index `(ticket_id, field)`.

---

## Summary Count by Application

| Django App | Entities | Release Tier |
|---|---|---|
| `core` | `OutboxEvent`, `IdempotencyRecord` *(+ base models)* | M |
| `accounts` | `User`, `Department`, `SupportTeam`, `TeamMembership` | M (+ R1 availability/auto-assign) |
| `tickets` | `TicketCategory`, `Ticket`, `Incident`, `ServiceRequest`, `Approval`, `Resolution`, `TicketComment`, `TicketAttachment`, `TicketAssignmentHistory`, `TicketStatusHistory`, `Feedback` | M (+ R1 approvals, checklist, feedback) |
| `sla` | `BusinessCalendar`, `WorkingHours`, `Holiday`, `SLAPolicy`, `SLATracking`, `Escalation` | M (+ R1 escalation ack) |
| `knowledge` | `KnowledgeCategory`, `KnowledgeArticle`, `TicketArticleLink`, `KnowledgeChunk` | R1 (+ A `KnowledgeChunk`) |
| `notifications` | `Notification`, `NotificationPreference` | M (`Notification`), R1 (`NotificationPreference`) |
| `analytics` | *(None — read-only queries only)* | R1 (+ A recurring/trends) |
| `audit` | `AuditLog` | M (+ R1 viewer) |
| `problems` | `Problem`, `ProblemIncident` | A |
| `automation` | `WorkflowRule`, `WorkflowExecution` | A |
| `ai` | `AIConversation`, `AIMessage`, `AISuggestion` | A |
