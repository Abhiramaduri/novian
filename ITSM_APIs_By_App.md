# ITSM Platform — API Endpoints by Django Application

Source: [ITSM_Platform_SRS.md](./ITSM_Platform_SRS.md) (Section 13).  
Base URL: `/api/v1` (except WebSocket `/ws/notifications/`).  
Release tags: **M** = MVP, **R1** = First complete release, **A** = Advanced enhancement.

## Global API Conventions (Section 13.1)

- **Format:** JSON, ISO 8601 UTC timestamps. Tickets are addressed by `number` (e.g., `INC-000123`, `REQ-000123`).
- **Auth & CSRF:** Session cookie + `X-CSRFToken` header on unsafe methods (`POST`, `PATCH`, `PUT`, `DELETE`). Unauthenticated calls return `401 not_authenticated`.
- **Pagination:** `?page=1&page_size=25` (max `100`), returning `{count, page, page_size, results}`.
- **Concurrency:** Mutating ticket actions require `version` (returns `409 version_conflict` on stale write).
- **Mass Assignment Protection:** Unknown or read-only fields in writes are rejected (`400 validation_error`).
- **Standard Error Format:**
  ```json
  {
    "error": {
      "code": "validation_error",
      "message": "Invalid input",
      "details": [{"field": "title", "message": "Required"}],
      "request_id": "b7f3c1"
    }
  }
  ```

---

## 1. `core`
*System health checks and allow-listed application settings.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| Liveness Check | `GET /health/live` | M | Public | No sensitive detail | `200` / `503` |
| Readiness Check | `GET /health/ready` | M | Public | Checks DB & core dependencies | `200` / `503` |
| Get Settings | `GET /settings` | M | Admin | Allow-listed configuration keys | `200` |
| Update Settings | `PATCH /settings` | M | Admin | Allow-listed keys only (never secrets) | `200` / `400` |

---

## 2. `accounts`
*Authentication, profile, users, departments, and support teams.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| Get CSRF Cookie | `GET /auth/csrf` | M | Public | Sets CSRF cookie for SPA | `204` |
| Login | `POST /auth/login` | M | Public | `email`, `password` (rate limited 5/min) | `200` user profile / `400` generic |
| Logout | `POST /auth/logout` | M | Any | Invalidates server session | `204` |
| Request Password Reset | `POST /auth/password-reset` | M | Public | `email` (rate limited 3/hr) | `202` always (no user enumeration) |
| Confirm Password Reset | `POST /auth/password-reset/confirm` | M | Public (token) | `uid`, `token`, `password` | `204` / `400` expired, used, or weak |
| Change Password | `POST /auth/password-change` | M | Any | `current`, `new` | `204` / `400` |
| Get Current User | `GET /me` | M | Any | Returns own profile | `200` profile |
| Update Current User | `PATCH /me` | M | Any | `full_name`, `phone`, `timezone` (`role` read-only) | `200` profile / `400` |
| Update Availability | `PATCH /me/availability` | R1 | Agent, Manager | `is_available` | `200` |
| List Users | `GET /users` | M | Admin; Manager (managed team members) | Filters + pagination | `200` page |
| Create User | `POST /users` | M | Admin | `email`, `full_name`, `role`, `department_id` | `201` / `409` duplicate email |
| Get User | `GET /users/{id}` | M | Admin | User detail | `200` |
| Update User | `PATCH /users/{id}` | M | Admin | `role`, `department`, `is_active` | `200` / `409` last admin rule |
| List Departments | `GET /departments` | M | Any | Department list | `200` |
| Create Department | `POST /departments` | M | Admin | `name`, `head_id` | `201` / `409` duplicate name |
| Update Department | `PATCH /departments/{id}` | M | Admin | `name`, `head_id`, `is_active` | `200` / `409` duplicate name |
| List Support Teams | `GET /teams` | M | Staff | Support teams list | `200` |
| Create Support Team | `POST /teams` | M | Admin | `name`, `manager_id`, `auto_assign` | `201` / `400` manager role required |
| Update Support Team | `PATCH /teams/{id}` | M | Admin | `name`, `manager_id`, `auto_assign`, `is_active` | `200` / `400` manager role required |
| Replace Team Members | `PUT /teams/{id}/members` | M | Admin | `user_ids` (staff only) | `200` / `400` |

---

## 3. `tickets`
*Categories, tickets (incidents & service requests), lifecycle, assignment, comments, attachments, approvals, checklists, and feedback.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List Active Categories | `GET /categories` | M | Any | `?type=INCIDENT\|SERVICE_REQUEST` | `200` active with `form_schema` |
| Create Category | `POST /categories` | M | Admin | Category fields + `form_schema` / `checklist_template` | `201` / `400` invalid schema |
| Update Category | `PATCH /categories/{id}` | M | Admin | Category fields + schema | `200` / `400` invalid schema |
| Create Ticket | `POST /tickets` | M | Any | `type`, `category_id`, `title` (5–200), `description` (10–10,000), `impact`/`urgency` or `form_data`; `Idempotency-Key` header | `201` ticket / `400`, `422` idempotency mismatch |
| List Tickets | `GET /tickets` | M | Scoped | Filters (`type`, `status`, `priority`, `category`, `team`, `assignee`, `search`, `mine=true`), sorting, pagination | `200` page |
| Get Ticket Detail | `GET /tickets/{no}` | M | Scoped | By ticket number (`INC-...` / `REQ-...`) | `200` detail / `404` out of scope |
| Update Ticket | `PATCH /tickets/{no}` | M | Assignee, Team Manager | `title`, `description`, `category`, `version` | `200` / `409` terminal or version conflict |
| Override Priority | `POST /tickets/{no}/priority` | M | Assignee, Team Manager | `priority`, `reason`, `version` | `200` / `403`, `409` |
| Accept Ticket | `POST /tickets/{no}/accept` | M | Agent in team | `version` | `200` / `409` already taken |
| Assign / Transfer / Release Ticket | `POST /tickets/{no}/assign` | M | Manager; current assignee | `team_id?`, `assignee_id` or `null`, `reason`, `version` | `200` / `400` ineligible assignee |
| Transition Ticket Status | `POST /tickets/{no}/transitions` | M | Per 9.1 state machine | `to_status`, `reason?`, `comment?`, `version` | `200` / `403`, `409` `invalid_transition` |
| Resolve Ticket | `POST /tickets/{no}/resolve` | M | Assignee | `code`, `notes` (min 10 chars), `troubleshooting_steps?`, `version` | `200` / `400`, `409` |
| Reopen Ticket | `POST /tickets/{no}/reopen` | M | Requester | `reason`, `version` | `200` / `409` already closed |
| List Comments | `GET /tickets/{no}/comments` | M | Scoped | Internal notes excluded for requester | `200` |
| Add Comment | `POST /tickets/{no}/comments` | M | Scoped (internal: staff only) | `body`, `visibility` (`PUBLIC`\|`INTERNAL`) | `201` / `403` requester posting internal |
| List Attachments | `GET /tickets/{no}/attachments` | M | Scoped | Internal attachments excluded for requester | `200` |
| Upload Attachment | `POST /tickets/{no}/attachments` | M | Scoped | Multipart file, `visibility` (max 10 MB, 10/ticket) | `201` / `413`, `415`, `409` count limit |
| Download Attachment | `GET /attachments/{id}/download` | M | Scoped + visibility | Returns 60s signed URL (`Content-Disposition: attachment`) | `200` URL / `409` not clean |
| Get Ticket History | `GET /tickets/{no}/history` | M | Scoped staff | Status & assignment history | `200` / `403` for requester |
| List Pending Approvals | `GET /approvals?mine=pending` | R1 | Approver | Pending approvals assigned to user | `200` |
| Decide Approval | `POST /approvals/{id}/decision` | R1 | Named approver | `decision` (`APPROVED`\|`REJECTED`), `comment` (required on reject) | `200` / `400`, `409` already decided |
| Update Checklist Item | `PATCH /tickets/{no}/checklist` | R1 | Assignee | `key`, `done`, `version` | `200` / `409` |
| Submit Ticket Feedback | `POST /tickets/{no}/feedback` | R1 | Requester | `rating` (1–5), `comment?` | `201` / `409` window closed or duplicate |

---

## 4. `sla`
*SLA policies, business calendars, at-risk monitoring, and escalation acknowledgement.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List SLA Policies | `GET /sla/policies` | M | Staff | Active/all SLA policies | `200` |
| Create SLA Policy | `POST /sla/policies` | M | Admin | `name`, `ticket_type`, `priority`, `category`, `calendar`, `response_minutes`, `resolution_minutes`, `warn_percent`, `pause_on_vendor` | `201` / `409` overlap, `400` target rules |
| Update SLA Policy | `PATCH /sla/policies/{id}` | M | Admin | Policy fields (not retroactive to existing clocks) | `200` / `409`, `400` |
| List Business Calendars | `GET /sla/calendars` | M | Staff | Calendars with working hours & holidays | `200` |
| Create Business Calendar | `POST /sla/calendars` | M | Admin | `name`, `timezone`, `is_24x7`, `hours`, `holidays` | `201` / `400` invalid zone or hours |
| Update Business Calendar | `PATCH /sla/calendars/{id}` | M | Admin | Calendar fields, hours, holidays | `200` / `400` |
| List At-Risk Tickets | `GET /sla/at-risk` | M | Staff (scoped) | `?team=...` (warned or breached running clocks) | `200` |
| Acknowledge Escalation | `POST /escalations/{id}/acknowledge` | R1 | Assignee, Manager | Marks escalation acknowledged | `200` |

---

## 5. `knowledge`
*Knowledge base articles, editorial workflow, and ticket linking.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| Search / List Articles | `GET /articles` | R1 | Visibility scoped | `?search=...&category=...` | `200` |
| Get Article Detail | `GET /articles/{id}` | R1 | Visibility scoped | Increments `view_count` for published articles | `200` / `404` |
| Create Article | `POST /articles` | R1 | Staff | `title`, `body`, `category`, `visibility` | `201` / `400` length limits |
| Update Article | `PATCH /articles/{id}` | R1 | Staff | Updates draft fields (`draft_title`, `draft_body`) | `200` / `400` |
| Transition Article State | `POST /articles/{id}/transitions` | R1 | Submit: Agent; Publish/Archive: Manager, Admin | `to_status` (`DRAFT`, `IN_REVIEW`, `PUBLISHED`, `ARCHIVED`) | `200` / `403`, `409` |
| Link Articles to Ticket | `PUT /tickets/{no}/articles` | R1 | Staff in scope | `article_ids` | `200` |

---

## 6. `notifications`
*In-app notifications, channel preferences, and WebSocket real-time hints.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List Notifications | `GET /notifications` | M | Own | `?unread=true` | `200` page + `unread_count` |
| Mark Notification Read | `POST /notifications/{id}/read` | M | Own | Marks single notification read | `204` |
| Mark All Read | `POST /notifications/read-all` | M | Own | Marks all own notifications read | `204` |
| Get Notification Preferences | `GET /notification-preferences` | R1 | Own | Per-event, per-channel preferences | `200` |
| Update Notification Preferences | `PUT /notification-preferences` | R1 | Own | `list` of `{event_type, in_app, email}` | `200` / `400` mandatory alert cannot be disabled |
| Notifications WebSocket | `WS /ws/notifications/` | R1 | Session auth + Origin check | Server-to-client hints only (`ticket.changed`, notifications) | Connected / Close on auth fail |

---

## 7. `analytics`
*Read-only operational metrics, SLA compliance, workload, CSV export, and recurring incidents.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| Analytics Summary | `GET /analytics/summary` | R1 | Manager (scoped), Admin; Agent (own) | `from`, `to` (max 366 days), `team`, `priority` | `200` aggregates |
| SLA Analytics | `GET /analytics/sla` | R1 | Manager (scoped), Admin; Agent (own) | `from`, `to`, `team`, `priority` | `200` aggregates |
| Workload Analytics | `GET /analytics/workload` | R1 | Manager (scoped), Admin; Agent (own) | `from`, `to`, `team`, `priority` | `200` aggregates |
| Export Analytics CSV | `GET /analytics/export.csv` | R1 | Manager, Admin | `from`, `to`, `team`, `priority` (formula-injection safe) | `200` CSV file |
| Recurring Incidents Report | `GET /analytics/recurring` | A | Manager | `days`, `threshold` | `200` |

---

## 8. `audit`
*Append-only audit log viewer.*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List Audit Logs | `GET /audit-logs` | R1 | Admin | Filters: `actor`, `action`, `object`, `range` (read-only) | `200` page |

---

## 9. `problems`
*Problem management and incident linking (Advanced).*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List Problems | `GET /problems` | A | Agent, Manager | Pagination & filters | `200` page |
| Create Problem | `POST /problems` | A | Agent, Manager | Problem fields | `201` |
| Get Problem Detail | `GET /problems/{id}` | A | Agent, Manager | Problem + linked incidents | `200` |
| Update Problem | `PATCH /problems/{id}` | A | Agent, Manager | Fields & `status` (enforces 9.13 guards) | `200` / `400`, `409` |
| Link Incidents to Problem | `PUT /problems/{id}/incidents` | A | Agent, Manager (incidents in scope) | `numbers` (ticket numbers) | `200` / `409` already linked |

---

## 10. `automation`
*Admin-configured workflow rules (Advanced).*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| List Workflow Rules | `GET /workflow-rules` | A | Admin | Ordered rules list | `200` |
| Create Workflow Rule | `POST /workflow-rules` | A | Admin | `name`, `trigger`, `conditions`, `actions`, `is_active`, `position` | `201` / `400` allow-list violation |
| Update Workflow Rule | `PATCH /workflow-rules/{id}` | A | Admin | Rule fields | `200` / `400` allow-list violation |

---

## 11. `ai`
*RAG support assistant and AI-assisted triage classification (Advanced).*

| API Name | Method & Path | Rel | Permission | Request / Notes | Success / Errors |
|---|---|---|---|---|---|
| Create AI Conversation | `POST /ai/conversations` | A | Any | Starts new assistant session | `201` |
| Send AI Message | `POST /ai/conversations/{id}/messages` | A | Owner | `text` (up to 2,000 chars) | `200` answer, citations, `sufficient`, fallback / `429` quota |
| Rate AI Answer | `POST /ai/messages/{id}/feedback` | A | Owner | `helpful` (boolean) | `204` |
| Escalate to Ticket Draft | `POST /ai/conversations/{id}/ticket-draft` | A | Owner | Produces editable ticket draft only | `200` draft |
| Get Ticket AI Suggestions | `GET /tickets/{no}/suggestions` | A | Staff in scope | Triage suggestions & duplicate candidates | `200` |
| Decide AI Suggestion | `POST /suggestions/{id}/decision` | A | Assignee, Team Manager | `accept` or `reject`, `version` | `200` / `409` stale |
