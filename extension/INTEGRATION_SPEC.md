# Repository Guardian Integration Specification

Version: 1.0
Status: Planned architecture with a disabled first-increment adapter
Scope: Chrome Manifest V3 extension

## 1. Product boundary

Repository Guardian is a local-first browser extension. The extension must remain usable without a website, user registration, remote server, PostgreSQL database, subscription, third-party account, or network connection.

The first implementation stores data only in `chrome.storage.local`. It performs no file reads, no automatic file mutations, and no API requests. The API adapter is an architectural seam, disabled by default.

The existing Python CLI remains independent. The extension must not read CLI internals or introduce runtime dependencies on it.

## 2. Data models

### 2.1 Profile

```json
{
  "name": "string",
  "role": "string",
  "workAreas": ["Game"],
  "tools": ["Unity", "Git"]
}
```

Field rules:

- `name` and `role`: trimmed strings, maximum 80 characters.
- `workAreas` and `tools`: arrays of known enum values.
- Profile data must contain no credentials or secrets.

### 2.2 Project

```json
{
  "id": "project-uuid",
  "name": "string",
  "description": "string",
  "engine": "Unity",
  "workAreas": ["Game", "Assets"],
  "tools": ["Unity", "Git"],
  "templateId": "template-uuid|null",
  "status": "active|paused|archived",
  "createdAt": "ISO-8601",
  "updatedAt": "ISO-8601"
}
```

Field rules:

- `id`: stable identifier, generated locally.
- `name`: required, trimmed, maximum 100 characters.
- `description`: maximum 500 characters.
- `engine`: trimmed, maximum 80 characters.
- `workAreas` and `tools`: strings arrays with bounded lengths.
- Timestamps use UTC ISO-8601.
- Deleting a project is not part of this increment; archive is reversible.

### 2.3 ProjectTemplate

```json
{
  "id": "template-uuid",
  "name": "string",
  "description": "string",
  "engine": "Unity",
  "workAreas": ["Game"],
  "tools": ["Unity", "Git"],
  "createdAt": "ISO-8601",
  "updatedAt": "ISO-8601"
}
```

Templates contain metadata only. A template must never imply that files, directories, or archives are copied or created automatically.

### 2.4 Preferences

```json
{
  "theme": "forest|elderwood",
  "onboardingComplete": true
}
```

## 3. Local storage contract

Keys:

- `rg.profile`
- `rg.preferences`
- `rg.projects`
- `rg.templates`

All reads and writes use `chrome.storage.local`. Storage errors are returned to the UI; failures must not be presented as successful saves.

Browser extension data is local to that browser profile and is not a guarantee of cross-device synchronization.

## 4. Project transfer format

### 4.1 JSON export

```json
{
  "format": "repository-guardian-local-export",
  "version": 1,
  "exportedAt": "ISO-8601",
  "profile": {},
  "projects": [],
  "templates": []
}
```

- Export is user initiated.
- Exported JSON is UTF-8.
- Maximum import size: 2 MB.
- Maximum projects: 500.
- Maximum templates: 200.
- Export must not include credentials or local file paths.

### 4.2 Import validation

Import must:

1. Parse JSON with a hard size limit.
2. Verify `format` and `version`.
3. Trim and length-limit text fields.
4. Filter invalid enum values.
5. Reject malformed top-level project/template records.
6. Require user confirmation before replacing local state.
7. Report a specific validation error without partially replacing data.

Conflicting IDs are resolved locally by preferring the imported record. The UI may present count and field differences before implementation of merge/sync features.

## 5. Proposed future API

The current release defines no network endpoint and makes no network request. Future endpoints are subject to explicit product approval and must remain optional.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/device/start` | Optional future device authorization |
| `POST` | `/api/v1/auth/device/token` | Optional future token exchange |
| `GET` | `/api/v1/me` | Optional future profile retrieval |
| `PUT` | `/api/v1/me` | Optional future profile update |
| `GET` | `/api/v1/projects` | Optional future project collection |
| `POST` | `/api/v1/projects` | Optional future project creation |
| `GET` | `/api/v1/projects/{projectId}` | Optional future project detail |
| `PUT` | `/api/v1/projects/{projectId}` | Optional future project update |
| `GET` | `/api/v1/templates` | Optional future template collection |
| `POST` | `/api/v1/templates` | Optional future template creation |
| `PUT` | `/api/v1/templates/{templateId}` | Optional future template update |
| `GET` | `/api/v1/sync/status` | Optional future sync status |
| `POST` | `/api/v1/sync/push` | Optional future explicit sync push |
| `POST` | `/api/v1/sync/pull` | Optional future explicit sync pull |

No endpoint is registered or available in this increment. Example paths must not be interpreted as implemented functionality.

## 6. Authorization

Future authorization must be optional. Preferred direction:

- Device authorization or short-lived access tokens.
- Secrets held outside extension source and never in export data.
- Least-privilege scopes for project and template synchronization.
- Explicit account-linking action.
- Revocation and sign-out available to the user.
- Local use continues with no account if authorization is absent.

Browser extension permissions should remain minimal. No future API integration may silently add `<all_urls>`, arbitrary file access, or local file-system mutation permissions.

## 7. Synchronization contract

Synchronization is not implemented. If approved later, it must be explicit and non-destructive.

Required future fields:

- `revision`: monotonically updated server revision.
- `updatedAt`: UTC ISO-8601 timestamp.
- `syncState`: `local-only|synced|conflict|pending-delete`.
- `deviceId`: non-secret locally generated synchronization device identifier.
- `baseRevision`: revision against which a local edit was made.

Recommended transport envelope:

```json
{
  "schemaVersion": 1,
  "requestId": "uuid",
  "deviceId": "uuid",
  "baseRevision": "string|null",
  "entity": "project",
  "entityId": "project-uuid",
  "payload": {},
  "updatedAt": "ISO-8601"
}
```

## 8. Conflict resolution

Future synchronization must detect conflicts from `baseRevision` and concurrent `updatedAt` values.

Resolution order:

1. Keep a local copy of every conflicting value.
2. Offer the user a field-level or record-level decision.
3. Choices: keep local, keep remote, or duplicate as a separate local record.
4. Never auto-delete an entity or overwrite fields silently.
5. Record the resolution and resulting revision.
6. Retry only after the conflict is resolved or explicitly accepted.

## 9. Error handling

The UI must distinguish:

- Validation errors.
- Local storage unavailable.
- Storage quota or write failures.
- Authorization required or expired.
- Network unavailable.
- Server unavailable.
- Invalid response schema.
- Conflict or stale revision.
- Permanent API rejection.

Current behavior:

- Storage failures are surfaced as messages.
- Invalid imports produce a validation message and no partial state change.
- API calls throw `"API integration is intentionally disabled..."`.
- The adapter exposes no HTTP implementation or fetch call.

Future APIs should use JSON problem details:

```json
{
  "type": "https://errors.repositoryguardian.local/conflict",
  "title": "Conflict",
  "status": 409,
  "detail": "The project changed on another device.",
  "code": "PROJECT_CONFLICT",
  "traceId": "opaque-request-id"
}
```

Secrets must never appear in error UI or logs.

## 10. Security and privacy

- No tracking analytics in the extension.
- No remote asset loading.
- No arbitrary website access.
- No credentials in local exports.
- No automatic upload or synchronization.
- Local state may be cleared from Settings.
- Future server integration requires a documented privacy notice and explicit opt-in.

## 11. Staged implementation

1. **Foundation**: complete local UI, storage, themes, and disabled adapter.
2. **Usability**: profile editing, project/template CRUD, validation, and import/export.
3. **Local capability bridge**: a separately reviewed integration with the Python CLI, without automatic mutation.
4. **Optional API contract**: real backend only after it exists and with explicit opt-in.
5. **Optional synchronization**: revisions, conflict UI, and explicit user-driven push/pull.
6. **Scanning modules**: Universal, Music, Video, Design, and Developer capabilities only after local foundations prove stable.
