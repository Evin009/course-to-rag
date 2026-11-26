# Mentor test MVP: design

Date: 2026-11-26. Status: approved in conversation ("yes and start the work fast").

## Intent

Get the course-to-PDF tool into a state where the faculty mentor can open a
link, sign in, and try it on their own: create a project, scan a Canvas
course or Rise link, extract, download PDFs. Parts that aren't supported yet
must say so clearly rather than break or hang. This is a usability test, not
production; AICC integration comes after.

## Goals

1. **Mentor can open the app** with a normal link and a sign-in, limited to
   allowed emails.
2. **Mentor can scan their own Canvas course** by pasting their own Canvas
   token, used for that scan only.
3. **A YouTube course never leaves the mentor stuck**: the runner starts by
   itself on Evin's Mac, and a waiting row can be extracted in the cloud
   with YouTube videos skipped.
4. Unsupported items (Storyline, SCORM, evaluation, AICC export, central
   runner, browser extension) are written down as future improvements.

## Non-goals

- No evaluation, no AICC integration, no Storyline or SCORM support.
- No USF (Microsoft) login, no Canvas OAuth.

## Anti-goals

- The mentor's Canvas token must never be saved (store, Firestore, logs,
  responses).
- The app must not become reachable by anyone with the link.

## Approaches

| Issue | Options considered | Picked |
|---|---|---|
| 1. Access | A. Google sign-in (IAP) on the Cloud Run service; B. shared password in the app; C. USF Microsoft login | **A**: no code change, allow-list by email. B is weaker; C needs USF IT and weeks. |
| 2. Canvas token | A. keep Evin's token only; B. optional token box per scan, not stored; C. Canvas OAuth | **B**: works now, rehearses the real per-instructor-token design. C needs a USF developer key. |
| 3. YouTube | A. runner auto-start on Evin's Mac; B. always-on machine; C. "skip YouTube videos" fallback | **A + C**: A runs YouTube courses fully when the Mac is on, C means the mentor always gets a PDF. B later. |

## Design

### 1. Google sign-in (IAP)
- Turn on Cloud Run's built-in IAP for `course-to-pdf` and grant
  `roles/iap.httpsResourceAccessor` to allowed emails (Evin's, then the
  mentor's). IAP's service agent gets `roles/run.invoker`.
- `deploy/gcp.sh` gains `ALLOWED_USERS` (comma-separated emails) so a
  re-run keeps the setup. Users outside the GCP organization may need a
  custom OAuth client; settle that when enabling.
- Result: `https://course-to-pdf-<number>.us-east1.run.app` opens a Google
  sign-in; the proxy is no longer needed.

### 2. Optional Canvas token
- `POST /api/projects` and `POST /api/projects/{id}/scan` accept an optional
  `canvas_token`. It is passed in memory to the scan only:
  `find_course_links(url, token)` → `canvas.find_linked_courses(url, client=CanvasClient(base, token))`.
  Empty means the server token (Secret Manager / `.env`).
- Never stored or logged. A 401 with a pasted token says the pasted token was
  rejected.
- UI: New project dialog gets a collapsed "Use your own Canvas token
  (optional)" password field, shown only for Canvas URLs, with "Used only to
  scan this course. Not saved." Rescan offers the same field.

### 3. Runner + skip-YouTube fallback
- Runner auto-start: Evin runs `deploy/install-runner-mac.sh` (already
  written); we verify from its log.
- New `POST /api/projects/{id}/links/{link_id}/skip-youtube`: only for a row
  that is queued for the local runner. Removes the queue entry and starts the
  cloud job for that row with `AICC_SKIP_YOUTUBE=1`.
- `export_course(..., skip_youtube=True)` leaves YouTube video blocks out of
  video processing and records a problem per video: "YouTube video skipped:
  local runner was offline". Row ends "Done with problems".
- Race guard: the runner checks that the queue entry still exists right
  before starting a course.
- UI: a waiting row shows "Skip YouTube videos and extract now".

### 4. Future improvements note
`docs/future-improvements.md`: Storyline (PrEP), SCORM (Week 8), evaluation,
AICC export and admin feature, per-instructor token via AICC, central
always-on runner with service account and offline alert, browser extension
for captions, two-runner locking, yt-dlp auto-update, stuck cloud rows,
budget alert, USF login.

## Left to the builder
Exact UI copy and styling, test layout, IAP command details.

## Needs Evin
- Run the runner installer.
- The mentor's Google account email (for the allow-list).
