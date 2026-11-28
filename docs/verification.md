# API and verification

Explore the live schema at /api/docs/ or import backend/openapi.yaml into an API client. Use the token returned by POST /api/auth/login/ as `Authorization: Token <key>`.

| Area | Endpoint |
| --- | --- |
| Authentication | POST /api/auth/register/, /api/auth/login/, /api/auth/logout/ |
| Profile | GET and PATCH /api/profile/ |
| Catalog | /api/buildings/, /api/rooms/?building=ID, /api/categories/ |
| Requests | GET and POST /api/requests/, GET and PATCH /api/requests/ID/ |
| Workflow | POST /api/requests/ID/actions/ |
| Evidence | POST /api/requests/ID/attachments/, GET /api/attachments/ID/file/ |
| Alerts | GET /api/notifications/, PATCH /api/notifications/ID/ |
| Reports | GET /api/reports/ |

Request creation and completion support multipart form data with a photo field. Use category and room IDs when creating a report. List endpoints are paginated. Request filters include search, status, priority, assigned, from_date, and to_date.

## Demonstration cases

| Case | Expected result |
| --- | --- |
| Register and sign in as a requester | Requester account and revocable token |
| Submit a description and photo from Android | Web desk can see the persisted request and evidence |
| Try another requester's details or image | HTTP 404 |
| Try assigning before review | Workflow rejects the action |
| Review, change priority, and assign in the web desk | Status Assigned, technician alert, and audit history |
| Sign in as the technician, start, and record work | In Progress and timestamped work updates |
| Complete with notes and photo | Completed and protected evidence |
| Sign in again as requester, open History, acknowledge | Closed with acknowledgment event |
| Open report as administrator | Counts and turnaround reflect the record |
| Sign out or use an expired token | Protected requests require authentication again |

See ../PROGRESS.md for executed checks and remaining verification.

## Repeat the live web and API demonstration

With Django running and the fictional accounts seeded, use the project virtual environment:

```powershell
& ./.venv/Scripts/python.exe scripts/demo_workflow.py
```

The script submits and completes a fictional request over HTTP using multipart photos, submits the administrator forms with session authentication and CSRF tokens, and verifies the closed audit event. It saves a demo record in the configured database. Use a development database.
