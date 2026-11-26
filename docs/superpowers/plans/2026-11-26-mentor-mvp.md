# Mentor Test MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the mentor open the cloud app with Google sign-in, scan their own Canvas course with a pasted token, and never get stuck on a YouTube course.

**Architecture:** The token travels in memory from the API request to the scan only. A new endpoint moves a runner-queued row to the cloud job with an `AICC_SKIP_YOUTUBE` flag that `export_course` honours. IAP is turned on for the existing Cloud Run service from `deploy/gcp.sh`.

**Tech Stack:** FastAPI, React/TypeScript (Vite), Firestore, Cloud Run jobs, Cloud Run IAP, pytest.

**Spec:** `docs/superpowers/specs/2026-11-26-mentor-mvp-design.md`

## Global Constraints

- The pasted Canvas token is never written to the store, Firestore, logs, or any response.
- Empty token means the server token (`CANVAS_TOKEN` from Secret Manager or `.env`).
- Skip-YouTube problem text: `YouTube video skipped: local runner was offline`.
- Token help text in the UI: `Used only to scan this course. Not saved.`
- The service stays `--no-allow-unauthenticated`; IAP is the only way in.

## Review Focus

1. Pasted token rejected by Canvas (401) → scan error names the pasted token, and the token doesn't appear in the error.
2. Token sent with a single Rise link (not Canvas) → ignored, scan works.
3. Skip pressed on a row that is not waiting for the runner (done, running, cloud-queued) → 409, nothing starts.
4. Runner picks up a row just after skip removed it → runner skips it (entry gone).
5. Skip on a course whose only videos are YouTube → PDF still made, one problem per skipped video.

---

### Task 1: Optional Canvas token for scans

**Files:**
- Modify: `src/aicc_demo/web/worker.py` (`find_course_links`, `Worker.start_scan`, `Worker._scan`)
- Modify: `src/aicc_demo/web/app.py` (`NewProject`, new `ScanRequest`, `create_project`, `rescan`)
- Test: `tests/test_web.py`

**Interfaces:**
- Produces: `find_course_links(url: str, canvas_token: str | None = None) -> list[dict]`; `Worker.start_scan(project_id: str, canvas_token: str | None = None) -> None`; request bodies `{"name","url","canvas_token"?}` and rescan `{"canvas_token"?}` (body optional).

- [ ] **Step 1: Write failing tests** `test_pasted_canvas_token_is_used_for_the_scan_and_not_stored` (monkeypatch `canvas.find_linked_courses` to record the client's token; create a project with `canvas_token="tok-123"`; assert recorded token is `"tok-123"` and `"tok-123"` is absent from `json.dumps(store.all())` and from the GET response text), `test_rejected_pasted_token_is_reported_without_echoing_it` (fake raises ValueError mentioning 401; scan error contains "Canvas token you entered" and not the token), `test_token_is_ignored_for_a_single_rise_link`, `test_rescan_accepts_a_token`.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_web.py -k token -q` → FAIL.
- [ ] **Step 3: Implement.** In `find_course_links`, build `canvas.CanvasClient(base_url, canvas_token)` when a token is given (base from `parse_canvas_course_url`) and pass it as `client=`. `_scan` catches `ValueError` from a pasted-token scan whose message mentions 401 and rewrites it to `"Canvas rejected the Canvas token you entered (401). Check it in Canvas → Account → Settings."`. `canvas_token: str | None = Field(default=None, max_length=500)`; strip, empty → None.
- [ ] **Step 4: Run** full `pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: let a scan use a pasted Canvas token without storing it`.

### Task 2: Skip YouTube videos for a runner-queued row

**Files:**
- Modify: `src/aicc_demo/export.py` (`export_course`), `src/aicc_demo/web/worker.py` (`run_extraction`, `CloudRunWorker`), `src/aicc_demo/web/job.py`, `src/aicc_demo/web/cloud_store.py`, `src/aicc_demo/web/runner.py` (`process_next`), `src/aicc_demo/web/app.py`
- Test: `tests/test_cloud.py`, `tests/test_export.py`

**Interfaces:**
- Produces: `export_course(..., skip_youtube: bool = False)`; `run_extraction(..., skip_youtube: bool = False)` (passes `skip_youtube=True` to `export_course` only when set, so existing fakes keep working); `CloudRunWorker.skip_youtube(project: dict, link: dict) -> None`; `FirestoreProjectStore.has_runner_entry(link_id: str) -> bool`; `POST /api/projects/{id}/links/{link_id}/skip-youtube` → project view, 409 unless the row is `queued` with `runner == "local"`, 404 in local mode.

- [ ] **Step 1: Failing tests:** `test_skip_youtube_leaves_youtube_videos_out_with_a_problem` (export with one YouTube and one Kaltura block; video processing called only for Kaltura; problems contain the exact skip text); `test_skip_youtube_moves_a_waiting_row_to_the_cloud_job` (queue entry removed, `run_job` called with `AICC_SKIP_YOUTUBE=1` and task_count 1, `runner` cleared); `test_skip_youtube_refused_for_rows_not_waiting_on_runner` (409 for done/running); `test_job_passes_skip_youtube_to_extraction`; `test_runner_ignores_an_entry_removed_before_start`.
- [ ] **Step 2: Run** `pytest tests/test_cloud.py tests/test_export.py -k skip -q` → FAIL.
- [ ] **Step 3: Implement.** `_launch_cloud(project, links, text_only, skip_youtube=False)` adds the env var only when True. `process_next` calls `store.has_runner_entry(link_id)` immediately before `run_extraction` and returns True without running when it's gone.
- [ ] **Step 4: Run** full `pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: extract a waiting YouTube course in the cloud with YouTube videos skipped`.

### Task 3: UI for token box and skip button

**Files:**
- Modify: `web/src/api.ts`, `web/src/types.ts`, `web/src/components/NewProjectDialog.tsx`, `web/src/components/ProjectView.tsx`, `web/src/components/StatusCell.tsx`, `web/src/styles.css`

- [ ] **Step 1:** `api.createProject(name, url, canvasToken?)`, `api.rescan(id, canvasToken?)`, `api.skipYoutube(projectId, linkId)`.
- [ ] **Step 2:** New project dialog: disclosure "Use your own Canvas token (optional)" shown when the URL contains `/courses/`; `type="password"`, `autoComplete="off"`, help text from Global Constraints; cleared after submit. When the server has no Canvas token, a Canvas URL is allowed if a token is pasted.
- [ ] **Step 3:** Rescan: when the project URL is Canvas, the rescan action offers the same optional field.
- [ ] **Step 4:** Waiting-for-runner row shows button "Skip YouTube videos and extract now".
- [ ] **Step 5:** `cd web && npm run build` → no type errors. Manual check in local app.
- [ ] **Step 6: Commit** `feat(ui): optional Canvas token and skip-YouTube button`.

### Task 4: Google sign-in (IAP) and deploy

**Files:**
- Modify: `deploy/gcp.sh`, `README.md`

- [ ] **Step 1:** In `gcp.sh`, after the service deploy: enable `iap.googleapis.com`, `gcloud beta run services update "$SERVICE" --region "$REGION" --iap`, grant `roles/run.invoker` to `service-$PROJECT_NUMBER@gcp-sa-iap.iam.gserviceaccount.com`, and for each email in `ALLOWED_USERS` grant `roles/iap.httpsResourceAccessor` via `gcloud beta iap web add-iam-policy-binding --resource-type=cloud-run --service=$SERVICE --region=$REGION`.
- [ ] **Step 2:** Run `bash -n deploy/gcp.sh`, then deploy with `ALLOWED_USERS=<Evin's GCP email>`.
- [ ] **Step 3:** Verify: unauthenticated `curl -sI <service URL>` → redirect to Google sign-in (302), not 200 or 403 from Cloud Run.
- [ ] **Step 4:** README: link-based access, `ALLOWED_USERS`, how to add the mentor.
- [ ] **Step 5: Commit** `feat(deploy): Google sign-in in front of the cloud app`.

### Task 5: Future improvements note

**Files:**
- Create: `docs/future-improvements.md`

- [ ] **Step 1:** Write the list from spec section 4, one short paragraph each (what, why it's deferred, rough size).
- [ ] **Step 2: Commit** `docs: list future improvements`.
