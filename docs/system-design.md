# System design

## Background and problem statement

Campus facility faults often arrive through separate messages and walk-ins. Staff need a central record with the location, priority, technician, and repair evidence. Requesters need a way to see the current status and confirm whether work is complete.

## Objectives

Centralize maintenance tracking from submission to closure. Authenticate web and mobile users, restrict each role to its responsibilities, preserve audit and assignment histories, record before and after photos, and report workload and resolution turnaround.

## Scope and requirements

The system handles campus buildings, rooms, categories, requester accounts, technician accounts, requests, assignments, photos, work notes, notifications, and reports. Android provides requester and technician access. Administrators use the web desk. Notifications are delivered in app. Network access is required to submit requests or see updates. The institution provisions administrators and technicians.

| Role | Use case | Result |
| --- | --- | --- |
| Requester | Register, sign in, update profile | Role stays requester and account details can be edited |
| Requester | Submit and track a request | Campus location, description, and optional photos are saved |
| Requester | Edit a submitted request | Owner can change eligible details before review |
| Requester | Acknowledge completed work | Request closes and acknowledgment is audited |
| Administrator | Manage facilities and categories | Catalog items are maintained or deactivated |
| Administrator | Review, prioritize, assign, reassign, and close | Dashboard, audit, and assignment histories reflect changes |
| Administrator | Inspect reports | Status totals, workload, breakdowns, and turnaround use live records |
| Technician | Start a job and add work notes and evidence | Only the current assignee can change the job |
| Technician | Complete a job | Completion notes and a photo are recorded |
| Mobile roles | Read alerts | Recipient can mark alerts read and open linked requests |

```mermaid
flowchart LR
  R[Requester] --> A[Flutter Android]
  T[Technician] --> A
  M[Maintenance administrator] --> W[Django web desk]
  A --> D[DRF API]
  W --> S[Workflow services]
  D --> S
  S --> P[(PostgreSQL)]
  S --> F[(Private image storage)]
```

```mermaid
flowchart LR
  R[Requester] --> Submit[Submit and track]
  R --> Ack[Acknowledge]
  M[Administrator] --> Catalog[Maintain catalog]
  M --> Assign[Review and assign]
  M --> Report[View reports]
  T[Technician] --> Progress[Record progress]
  T --> Complete[Complete with evidence]
```

```mermaid
stateDiagram-v2
  [*] --> Submitted
  Submitted --> UnderReview: Administrator reviews
  UnderReview --> Assigned: Administrator assigns
  Assigned --> InProgress: Technician starts
  InProgress --> Completed: Technician completes with notes and evidence
  Completed --> Closed: Requester acknowledges or administrator closes
```

## Entity relationship diagram

```mermaid
erDiagram
  BUILDING ||--o{ ROOM : contains
  ROOM ||--o{ SERVICE_REQUEST : locates
  CATEGORY ||--o{ SERVICE_REQUEST : classifies
  USER ||--o{ SERVICE_REQUEST : submits
  USER o|--o{ SERVICE_REQUEST : works
  SERVICE_REQUEST ||--o{ ATTACHMENT : documents
  SERVICE_REQUEST ||--o{ REQUEST_EVENT : records
  SERVICE_REQUEST ||--o{ ASSIGNMENT : tracks
  SERVICE_REQUEST ||--o{ WORK_UPDATE : logs
  SERVICE_REQUEST ||--o{ NOTIFICATION : triggers
  USER ||--o{ NOTIFICATION : receives
  USER ||--o{ ASSIGNMENT : assigned
  USER ||--o{ WORK_UPDATE : writes
  USER ||--o{ REQUEST_EVENT : acts
  USER ||--o{ ATTACHMENT : uploads
```

## Data dictionary

All campus models use a generated bigint primary key. Django Auth persists password hashes, sessions, permissions, and token records in its own tables.

| Entity | Domain fields |
| --- | --- |
| User | Unique username, password hash, name, email, role, active flag, Django permissions |
| Building | Name, unique code, active flag |
| Room | Building foreign key, room number, description, active flag. Building and number are unique together |
| Category | Unique name, description, active flag |
| ServiceRequest | Unique request number, requester, technician, category, room, description, priority, status, submitted/completed/closed times, completion notes |
| RequestEvent | Request, actor, action, resulting status, remarks, created time |
| Assignment | Request, assigning administrator, technician, created time |
| WorkUpdate | Request, technician, notes, created time |
| Attachment | Request, uploader, private JPEG storage key, MIME type, completion flag, created time |
| Notification | Recipient, request, message, read flag, created time |

A request's building follows its room relationship. Turnaround is the elapsed time from submission to completion. Unresolved counts exclude Completed and Closed requests. Files are re-encoded into JPEG and served by permission-checked endpoints.
