# Course Extractor

Turns Articulate Rise courses into PDFs for the AI Course Companion (AICC):
text, images, attachments, video transcripts and on-screen text from video
frames, in reading order. Paste one Rise link, or a Canvas course URL to
find and extract every Rise module linked in it.

## Inputs

| Link | Token needed |
|---|---|
| Rise share link (`share.articulate.com/...`) | No |
| Rise web export (`.../index.html`) | No |
| Canvas course (`<school>.instructure.com/courses/<id>`) | Yes: Canvas → Account → Settings → **New Access Token** |

Videos: YouTube and Kaltura captions (Whisper if none), Articulate-hosted
captions, keyframes every 10 s with OCR.

## Run locally

Needs Python 3.11+, Node 18+, and `brew install ffmpeg tesseract deno`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[web,dev]"
cd web && npm install && npm run build && cd ..
echo "CANVAS_TOKEN=<your-token>" > .env    # only for Canvas courses
python webapp.py                           # http://127.0.0.1:8000
```

In the app: **New project** → paste a link → tick courses → **Extract** →
download PDFs (one at a time or as a zip).

Command line: `python extract.py <rise-link>` (one course) or
`python canvas.py <canvas-course-url> --extract all`.

Tests: `pytest`

## Cloud (Google Cloud)

```bash
PROJECT_ID=<project> REGION=us-east1 ACCESS=password ./deploy/gcp.sh
```

Builds and deploys the web app (Cloud Run service), extraction jobs (Cloud
Run job, one task per course), projects (Firestore), PDFs (Cloud Storage)
and the Canvas token (Secret Manager). Prints the link. Safe to re-run.

- **Test login** (`ACCESS=password`): a name plus a shared password
  (`APP_PASSWORD` in `.env`, generated on first run). Each name sees only
  its own projects. Testing only; AICC's login replaces it. Code:
  `src/aicc_demo/web/test_login.py`, `web/src/components/LoginScreen.tsx`.
- **Canvas token:** testers paste their own in New project. It's used for
  that scan only and never saved. Without one, the server's token is used.

## YouTube runner

YouTube blocks cloud servers, so courses with YouTube videos wait for a
runner on a normal network. It only makes outgoing requests.

```bash
pip install -e ".[cloud]" && gcloud auth application-default login
python runner.py --project <project>                    # run now
PROJECT_ID=<project> ./deploy/install-runner-mac.sh     # or auto-start on a Mac
```

When the runner is off, a waiting row offers **Skip YouTube videos and
extract now**.

## Not supported yet

Articulate Storyline courses; SCORM packages that only open inside Canvas;
export into AICC course materials. Planned for AICC: a professor "Extract
lecture materials" page that uses AICC's login and stored Canvas token,
with one always-on runner for YouTube.
