# Capstone progress and verification

| Phase | Status | Result |
| --- | --- | --- |
| 1. Environment | Implemented and tested | Initialized Git and set up Python dependencies, portable PostgreSQL, Flutter, the Android SDK, and an API 36 emulator. |
| 2. Backend | Implemented and tested | Applied PostgreSQL migrations. Django system checks and migration consistency checks passed. Generated and validated the OpenAPI schema. |
| 3. Web administration | Implemented and tested | Verified the dashboard, reports, user provisioning, request details, review, priority, assignment, photos, and audit history. Cross-browser layout review is outstanding. |
| 4. Flutter | Implemented and tested | Both mobile roles signed in on the emulator. Verified request form selection, the Android photo picker, history, notifications loading, work notes, completion, and acknowledgment using the local DRF API. |
| 5. Integration | Implemented and tested | Android request CM-1C6DB0D3ACB742EC933AAB58595D9982 reached Closed with two photos, a work update, and all eight expected audit events. The administrator web detail page showed the photos, completion notes, and acknowledgment for that same request. |
| 6. Testing and debugging | Implemented and tested | Five Django tests passed on PostgreSQL and two Flutter tests passed. A second Android workflow passed after correcting refresh callbacks discovered in the first device run. Flutter analysis reported informational Material import deprecations. |
| 7. Deployment and documentation | Implemented and tested locally | The signed test release APK compiled, installed, and launched on the Android emulator. The local Django service is running. The installation guide includes Waitress deployment, HTTPS configuration, Android signing, and Windows commands. |

## Completion checklist

| Requirement | Classification | Evidence |
| --- | --- | --- |
| Running Django, PostgreSQL connection, and migrations | Implemented and tested | Local server, migrated PostgreSQL database, live authenticated requests |
| Registration, login, logout, profile updates, role permissions, and token expiry | Implemented and tested | Django tests and live Android sign-in and sign-out |
| Building, room, and category management | Implemented and tested | PostgreSQL CRUD tests and live mobile catalog selections |
| Request creation, pending edits, and private photo uploads | Implemented and tested | API integration tests and live Android multipart upload and protected image retrieval |
| Review, priority, assignment, and reassignment | Implemented and tested | Web forms, PostgreSQL tests, and live technician job display |
| Workflow, work updates, completion, and requester tracking | Implemented and tested | Android submission through acknowledgment and persisted PostgreSQL audit |
| Notifications, including unread state and marking as read | Implemented and tested | Android notification list and authenticated DRF tests |
| Audit history and administrator reports | Implemented and tested | Activity detail, status and workload calculations, and administrative report rendering |
| Swagger and OpenAPI | Implemented and tested | Schema validation and live Swagger HTTP 200 |
| Installation, manuals, diagrams, and demo setup | Implemented and tested locally | Native Windows tooling, generated migration, seeded demo and persistent live workflow |
| Android release APK | Implemented and tested | Built, signature verified, and installed and launched on the emulator. Release artifact in mobile/build/app/outputs/flutter-apk/app-release.apk |
| Physical Android hardware and cross-browser review | Implemented but not tested | Emulator and HTTP/browser-form verification were available |
| Production deployment and distribution signing | Blocked | A real HTTPS hostname, hosting access, and the institution's release key were not provided. The test release uses the debug key and an example HTTPS API address. |

Django's deployment check reports HSTS subdomain coverage and preload advisories. Those browser policies depend on the campus domain and its HTTPS rollout.
