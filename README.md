# AICC Demo

A demonstration pipeline that ingests an Articulate Rise course (text, images,
and embedded/hosted video), transcribes its videos via YouTube captions
(falling back to ASR where out of scope), and chunks the result into small,
citable text passages for retrieval — showing that a well-structured text
pipeline costs far fewer LLM tokens than feeding raw video directly to a
model, while still answering course questions with an accurate citation back
to the source lesson and timestamp.

## Setup

### System dependencies

Beyond the Python packages, this project shells out to two binaries that must
be installed on the system:

- **ffmpeg** — used to extract keyframes from downloaded videos (and by
  `yt-dlp` to merge separate video/audio streams).
- **tesseract** — the actual OCR engine. The `pytesseract` pip package is only
  a wrapper; without the binary, OCR calls fail. Image/frame OCR failures are
  caught and logged, so the run degrades to "no text from that image" rather
  than crashing, but you lose all OCR-derived chunks.

On macOS: `brew install ffmpeg tesseract`.

### Environment variables

- **`GEMINI_API_KEY`** — used by the answer-generation step (Gemini). If it is
  missing or misconfigured, generation fails and the demo falls back to
  printing the top retrieved chunk's raw text. That is a legitimate
  degraded-but-working mode, not a hard requirement — the retrieval and
  citation parts of the demo still work without it.

### Python setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Running the tests

```bash
pytest
```

(No manual `PYTHONPATH` export needed — `pyproject.toml`'s
`[tool.pytest.ini_options]` sets `pythonpath = ["src"]`.)

## Extracting a course to PDF

```bash
python extract.py https://share.articulate.com/<share-id>
```

Pass any Articulate Rise course link. Two kinds work:

- **Share links** hosted by Articulate (`share.articulate.com/<id>`,
  `rise.articulate.com/share/<id>#/...`, or a bare share id). The course
  JSON comes from Articulate's instant-links API.
- **Web exports** hosted anywhere (Rise "Publish → Web", e.g.
  `https://usfcourseresources.z13.web.core.windows.net/eng/cot5407/asymptotic/index.html`).
  The course JSON is read from the export's `runtime-data.js` (base64 inside
  a `__jsonp(...)` call) and files from its `assets/` folder.

Videos embedded from YouTube, Kaltura or another site yt-dlp supports get
captions (Whisper if there are none), keyframes and OCR; videos uploaded to
Articulate use their bundled captions. PDF attachments have their text
added to the course PDF. Outputs go to
`data/<course-title>/` (override with `-o`), except the PDF:

- `course_text.json` / `course_text.md` — course text labeled
  `section` / `title` / `heading` / `paragraph` / `list_item`, plus `image` /
  `video` blocks, in reading order
- `course_package.json` — the same blocks plus transcripts, kept keyframes
  and OCR text
- `pdf/<course-title>.pdf` (in the project root, override with
  `--pdf-dir`) — text, images, video keyframes and the transcript spoken
  after each keyframe, interleaved in reading order, for the AI Course
  Companion

Options: `--interval N` seconds between sampled video frames (default 10),
`--max-frames N` frames per video in the PDF (default 15, `0` = no cap),
`--text-only` to skip video processing. Downloaded videos and captions are
cached in the output folder, so re-runs skip the downloads.

`python -m aicc_demo <link>` also works when `src/` is importable. (Inside
iCloud Drive the editable install can be skipped: iCloud marks the venv's
`.pth` files hidden and Python 3.13 ignores hidden `.pth` files, which is why
`extract.py` and `demo.py` add `src/` to the path themselves.)

## Web UI

```bash
pip install -e ".[web]"                      # FastAPI + uvicorn
cd web && npm install && npm run build && cd ..   # once, and after UI changes
python webapp.py                             # opens http://127.0.0.1:8000
```

Create a project (named after the course) from a Canvas course URL or a
single Rise link. The app lists every course it finds, grouped by Canvas
module; tick rows (or select all), choose whether to include videos, and
press **Extract**. Rows update live (queued → running "Video 3 of 8" →
done / failed with Retry); SCORM packages are shown but can't be ticked.
PDFs are saved in `pdf/<project-name>/` and can be downloaded per row or
all at once as a zip. Projects are kept in `data/web/projects.json`.

Two extractions run at a time; the same course listed in two projects is
never extracted twice at once. For UI work, `npm run dev` (in `web/`) serves
the frontend on :5173 with hot reload and forwards `/api` to `python webapp.py`.

## Deploying to Google Cloud

The same app runs in your own Google Cloud project: the web UI as a private
Cloud Run service, each extraction as a Cloud Run job (one task per
course, in parallel), projects in Firestore, PDFs in Cloud Storage as
`gs://<bucket>/<project-name>/NN-<course-title>.pdf`, and the Canvas token
in Secret Manager. Locally nothing changes; `AICC_MODE=cloud` switches it.

One-time setup on your Mac:

```bash
brew install --cask google-cloud-sdk
gcloud auth login                     # opens your browser
```

Create a project with billing enabled in the Cloud console, then:

```bash
PROJECT_ID=your-project-id REGION=us-east1 ALLOWED_USERS="you@gmail.com,mentor@gmail.com" ./deploy/gcp.sh
```

The script prints the app's link. Opening it asks for a Google sign-in, and
only the accounts in `ALLOWED_USERS` get in (Cloud Run's built-in IAP). To
let someone else in, re-run with their email added. Without
`ALLOWED_USERS` the app stays private to your own gcloud login: open it with
`gcloud run services proxy course-to-pdf --region us-east1 --port 8090` and
http://127.0.0.1:8090.

For testers without a Google account in your organization, deploy with
`ACCESS=password` instead: anyone with the link sees a login screen asking
for **a name and the shared password** (`APP_PASSWORD` in `.env`, created
on first run). The name keeps each tester's projects and PDFs apart
(`gs://<bucket>/<name>/<project>/...`); using the same name again shows the
same projects. Names aren't secret, so this only separates trusted testers.
It is test scaffolding: all of it lives in `src/aicc_demo/web/test_login.py`
and `web/src/components/LoginScreen.tsx`, and it is off unless
`APP_PASSWORD` is set. Inside AICC, AICC's login replaces it.

New project accepts an optional Canvas token, so someone can scan their own
Canvas course: it is used for that scan only and never saved. Without one
the app uses the server's token (Secret Manager).

YouTube refuses downloads from cloud servers, so courses with YouTube videos
wait for a local runner on a machine on an ordinary network. Keep this running
(it only makes outgoing requests; a stopped runner just leaves courses queued):

```bash
caffeinate -i python runner.py --project your-project-id   # needs ffmpeg, tesseract, deno, gcloud login
```

To start it automatically at login and after crashes on a Mac, run
`PROJECT_ID=your-project-id ./deploy/install-runner-mac.sh` once
(`./deploy/install-runner-mac.sh uninstall` removes it). A row waiting for
the runner also offers **Skip YouTube videos and extract now**: the course
is extracted in the cloud straight away, and each YouTube video is listed as
missing from the PDF.

Not supported yet: see [docs/future-improvements.md](docs/future-improvements.md).

`deploy/gcp.sh` is safe to re-run; it rebuilds the image (with Cloud
Build, so Docker isn't needed locally) and updates the service and job.

## Extracting every course linked in a Canvas course

```bash
python canvas.py https://usflearn.instructure.com/courses/<course-id>                 # list
python canvas.py https://usflearn.instructure.com/courses/<course-id> --extract all   # list + PDFs
python canvas.py https://usflearn.instructure.com/courses/<course-id> --extract 1,3-5
```

Walks the course's modules through the Canvas REST API, reads every Page
(and External URL) item, and lists, by module, the Rise courses the
instructor linked: share links, old `rise.articulate.com/share/...` links
(resolved to their current share link) and web exports (e.g.
`webapps.usf.edu/courseresources/...`, which redirects to Azure).
`--extract` runs the normal pipeline on the chosen courses; PDFs go to
`pdf/`. One failing course does not stop the others. `--json FILE` saves
the list.

Canvas needs a login, so create a personal access token once: Canvas →
Account → Settings → **+ New Access Token**, then put it in a `.env` file in
the project root (git-ignored):

```
CANVAS_TOKEN=your-token-here
```

(or `export CANVAS_TOKEN=...`). Only discovery uses the token; the linked
Rise courses are public.

### Frame sampling experiment

```bash
python scripts/frame_experiment.py data/<course-folder> --intervals 3 5 10 15
```

Re-extracts frames from already-downloaded videos at each interval and
reports frames kept after the blank and near-duplicate filters, disk size,
and how many kept frames carry OCR-readable text.

## Running the retrieval demo

```bash
python demo.py https://share.articulate.com/<share-id> ["question"] [-o data/<folder>]
```

Pass `-o` pointing at a folder from an earlier `extract.py` run to reuse its
downloaded videos and captions.

This fetches the course, transcribes its videos, builds citable chunks,
prints a token-cost comparison (raw video vs. pipeline output) with a
transcription-coverage caveat, and answers a question with a citation.
