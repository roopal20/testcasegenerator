# User Login Feature

## User Story
As a registered user, I want to log in with my email and password so that I can access my account dashboard.

## Acceptance Criteria
1. User can log in with a valid email and password (min 8 characters).
2. Invalid email format shows: "Please enter a valid email address."
3. Wrong password shows: "Invalid email or password." (no hint which field failed).
4. Account locks after 5 failed attempts within 15 minutes.
5. "Remember me" keeps the session active for 30 days.
6. Password field masks input; toggle to show/hide password is available.
7. Successful login redirects to /dashboard within 2 seconds.

## Non-Functional Requirements
- Login API response time under 500ms at p95.
- Passwords must never appear in logs.

## API Specification

### POST /api/v1/auth/login
Authenticate a user with email and password.

**Request Body (JSON):**
```json
{
  "email": "user@example.com",
  "password": "string (min 8 chars)",
  "remember_me": false
}
```

**Responses:**
| Status | Body |
|--------|------|
| 200 | `{"token": "...", "expires_in": 3600, "redirect_url": "/dashboard"}` |
| 400 | `{"error": "Please enter a valid email address."}` |
| 401 | `{"error": "Invalid email or password."}` |
| 423 | `{"error": "Account locked. Try again in 15 minutes."}` |
| 429 | `{"error": "Too many requests."}` |

### GET /api/v1/auth/session
Returns current session info. Requires `Authorization: Bearer <token>`.

**Responses:**
| Status | Body |
|--------|------|
| 200 | `{"user_id": "...", "email": "...", "expires_at": "..."}` |
| 401 | `{"error": "Unauthorized"}` |

### POST /api/v1/auth/logout
Invalidates the current session. Requires Bearer token.

**Responses:**
| Status | Body |
|--------|------|
| 204 | No content |
| 401 | `{"error": "Unauthorized"}` |
