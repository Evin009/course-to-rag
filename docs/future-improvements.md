# Future improvements

Things deliberately left out of the mentor test MVP (Nov 2026), roughly in
the order we expect to need them. Sizes are rough.

## AICC integration
- **Export to AICC.** Write each course's PDF into the AICC course folder
  (`{univ}/{year}/{semester}/{course}/materials/`) and add its text as an
  entry in `materials_parsed.json`, which AICC reads as the course's
  knowledge source. Start with a test course in the `aicc-sandbox` bucket.
  About 1–2 days.
- **Professor feature inside AICC.** An "Extract lecture materials" page in
  the AICC admin app that lists the Rise modules of the instructor's course
  and runs the extractor. The admin app isn't in the sandbox repo yet; ask
  where it lives. Several days.
- **Use the instructor's own Canvas token from AICC.** AICC already keeps
  an encrypted, auto-refreshed token per course
  (`CanvasTokenManager::getValidToken`). Do discovery in AICC (port
  `canvas.py` to PHP) and send only Rise links to the extractor, so the
  extractor never holds a Canvas token. Needs the developer key to allow
  the module and page endpoints. About 1 day plus USF approvals.
- **Move to AICC's Google Cloud.** Re-run `deploy/gcp.sh` against their
  project, then shut ours down. Depends on their access rules.

## Course types not supported yet
- **Articulate Storyline (e.g. the PrEP course).** A different format from
  Rise; needs its own reader for Storyline's published HTML5 output. About
  1–2 days.
- **SCORM packages that only play inside Canvas (e.g. COT5407 Week 8).**
  They launch through a Canvas tool, so we may not be able to fetch them.
  Ask the instructor for the Rise share link or web export instead; look
  into the tool launch only if that's common.

## YouTube
- **Central always-on runner.** A lab PC, mini PC or campus VM instead of
  Evin's laptop, signed in with a dedicated service account (queue and
  bucket only), so courses with YouTube videos never wait for a laptop.
  About half a day once a machine exists.
- **Offline alert.** Email the team when the runner hasn't checked in for
  15 minutes. The heartbeat already exists. A few hours.
- **Two runners safely.** Claim a queue entry in a Firestore transaction so
  two runners never take the same course. A few hours.
- **Keep yt-dlp current.** Update it whenever the runner starts; YouTube
  changes break old versions every few months. An hour.
- **Browser extension for captions.** If no central machine is possible: a
  Chrome extension reads YouTube captions from the professor's own browser.
  Captions only, no frames. Several days.
- **Prefer Kaltura.** Policy, not code: Kaltura videos work fully in the
  cloud.

## Cloud and operations
- **Test login names aren't secret.** The cloud test app's login is a
  name plus one shared password; anyone with the password can type another
  tester's name and see their projects. Fine for trusted testers. Goes away
  with AICC's login (only `current_user` in `test_login.py` changes).
- **USF login.** Replace Google sign-in with USF's Microsoft login (or
  AICC's admin login after integration). Needs USF IT to register the app.
- **Stuck rows after a cloud task crashes.** A task killed by Cloud Run
  (out of memory, timeout) leaves its row "Running" forever. Mark rows
  failed when their execution has ended. A few hours.
- **Budget alert** on the Google Cloud project.
- **Canvas sign-in button (OAuth)** instead of pasting a token, if the tool
  is used outside AICC. Needs a USF developer key.

## Research
- **Evaluation.** Compare AICC's answers with and without our PDFs on
  20–30 real course questions, plus token cost against raw video and how
  much on-screen text OCR adds beyond the captions.
