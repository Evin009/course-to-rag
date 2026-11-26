from pathlib import Path
import json
from unittest.mock import MagicMock, patch

import pytest

from aicc_demo.cli import main
from aicc_demo.export import DEFAULT_PDF_DIR
from aicc_demo.sources import CourseSource, export_asset_url
from aicc_demo.export import choose_keyframes, clean_ocr_text, export_course, pick_frames, slugify, spread_evenly

RAW_COURSE = {"course": {
    "title": "Suture Course",
    "shareId": "9enP3jMLBp-wenr5LIa0R",
    "description": "",
    "lessons": [{"id": "l1", "title": "Knots", "type": "blocks", "items": [
        {"type": "text", "items": [{"paragraph": "<p>Square knot.</p>"}]},
        {"type": "multimedia", "items": [{"media": {"embed": {"originalUrl": "https://youtu.be/abcdefghijk", "title": "Knot video"}}}]},
    ]}],
}}


def test_slugify_makes_safe_short_folder_names():
    assert slugify("Introduction to Suture Materials & Techniques!") == "introduction-to-suture-materials-techniques"
    assert slugify("???") == "course"


def test_clean_ocr_text_keeps_words_and_drops_noise_lines():
    assert clean_ocr_text("Needle Driver\n~|| ,;\nx\n  3/8 curve  ") == "Needle Driver\n3/8 curve"


def test_spread_evenly_keeps_first_last_and_order():
    assert spread_evenly(list(range(10)), 4) == [0, 3, 6, 9]
    assert spread_evenly([1, 2], 5) == [1, 2]
    assert spread_evenly([1, 2, 3], None) == [1, 2, 3]


def test_choose_keyframes_keeps_text_frames_then_spreads_the_rest():
    frames = [{"seconds": s, "ocr": "Square knot" if s in (40, 70) else ""} for s in range(0, 100, 10)]

    chosen = choose_keyframes(frames, 4)

    assert [k["seconds"] for k in chosen] == [0, 40, 70, 90]
    assert choose_keyframes(frames, None) == frames


def test_export_course_writes_text_package_and_pdf_from_a_link(tmp_path):
    frame = tmp_path / "frame_0002.jpg"

    with patch("aicc_demo.sources.fetch_course_json", return_value=RAW_COURSE) as mock_fetch, \
         patch("aicc_demo.export.get_transcript", return_value=[{"start": 11, "end": 14, "text": "tie it"}]), \
         patch("aicc_demo.export._download_video", return_value="/fake/video.mp4"), \
         patch("aicc_demo.export.extract_frames", return_value=[str(frame)]) as mock_extract, \
         patch("aicc_demo.export.select_keyframes", side_effect=lambda frames: frames), \
         patch("aicc_demo.export.ocr_image", return_value="Square Knot"), \
         patch("aicc_demo.export.render_course_pdf", side_effect=lambda course, path: path) as mock_render:
        outputs = export_course(
            "https://share.articulate.com/9enP3jMLBp-wenr5LIa0R#/lessons/x",
            output_dir=str(tmp_path / "out"),
            interval_seconds=10,
            pdf_dir=str(tmp_path / "pdf"),
        )

    mock_fetch.assert_called_once_with("9enP3jMLBp-wenr5LIa0R")
    assert mock_extract.call_args[0][2] == 10
    assert outputs["pdf"] == str(tmp_path / "pdf" / "suture-course.pdf")
    package = json.load(open(outputs["course_package"]))
    video = package["lessons"][0]["blocks"][1]
    assert video["transcript"][0]["text"] == "tie it"
    assert video["keyframes"] == [{"path": str(frame), "seconds": 10, "ocr": "Square Knot"}]
    assert "Square knot." in open(outputs["course_text_md"]).read()
    mock_render.assert_called_once()


def test_export_course_text_only_skips_video_work(tmp_path):
    with patch("aicc_demo.sources.fetch_course_json", return_value=RAW_COURSE), \
         patch("aicc_demo.export.get_transcript") as mock_transcript, \
         patch("aicc_demo.export._download_video") as mock_video, \
         patch("aicc_demo.export.render_course_pdf", side_effect=lambda course, path: path):
        export_course("9enP3jMLBp-wenr5LIa0R", output_dir=str(tmp_path), include_video=False, pdf_dir=str(tmp_path / "pdf"))

    mock_transcript.assert_not_called()
    mock_video.assert_not_called()


def test_cli_rejects_input_that_is_not_a_link(capsys):
    assert main(["not a course link"]) == 2
    assert "Not an Articulate Rise course link" in capsys.readouterr().err


def test_cli_reports_a_site_with_no_rise_course(capsys):
    with patch("aicc_demo.sources.requests.get", return_value=MagicMock(status_code=404)):
        assert main(["https://example.com/not-a-course/index.html"]) == 2
    assert "No Rise course found at https://example.com/not-a-course/" in capsys.readouterr().err


def test_pdf_text_reads_pages_and_caps_length(tmp_path):
    from reportlab.pdfgen import canvas
    from aicc_demo.export import pdf_text

    path = tmp_path / "handout.pdf"
    c = canvas.Canvas(str(path))
    c.drawString(72, 720, "FindMin pseudocode")
    c.showPage()
    c.drawString(72, 720, "Loop over data[1..n]")
    c.save()

    assert pdf_text(str(path)) == "FindMin pseudocode\n\nLoop over data[1..n]"
    assert pdf_text(str(path), max_chars=7) == "FindMin […]"


def test_export_course_handles_web_export_attachments(tmp_path):
    raw = {"course": {"title": "COT", "lessons": [{"id": "l1", "title": "Intro", "type": "blocks", "items": [
        {"type": "multimedia", "items": [{"media": {"attachment": {
            "key": "Find Min.pdf", "originalUrl": "Find Min.pdf", "mimeType": "application/pdf"}}}]},
    ]}]}}
    source = CourseSource("export", raw, export_asset_url("https://site.example/c/"), "https://site.example/c/")

    with patch("aicc_demo.export.load_course", return_value=source), \
         patch("aicc_demo.export._download_file_directly", return_value=str(tmp_path / "Find Min.pdf")) as mock_dl, \
         patch("aicc_demo.export.pdf_text", return_value="pseudocode"), \
         patch("aicc_demo.export.render_course_pdf", side_effect=lambda course, path: path):
        outputs = export_course("https://site.example/c/index.html", output_dir=str(tmp_path), pdf_dir=str(tmp_path / "pdf"))

    mock_dl.assert_called_once_with("https://site.example/c/assets/Find%20Min.pdf", str(tmp_path))
    block = json.load(open(outputs["course_package"]))["lessons"][0]["blocks"][0]
    assert block["label"] == "attachment" and block["title"] == "Find Min.pdf" and block["text"] == "pseudocode"


def test_cli_passes_options_through(tmp_path):
    with patch("aicc_demo.cli.export_course", return_value={"course_text_md": "a.md", "pdf": "a.pdf"}) as mock_export:
        assert main(["https://share.articulate.com/9enP3jMLBp-wenr5LIa0R", "-o", str(tmp_path),
                     "--interval", "5", "--max-frames", "0", "--text-only"]) == 0

    mock_export.assert_called_once_with(
        "https://share.articulate.com/9enP3jMLBp-wenr5LIa0R",
        output_dir=str(tmp_path),
        interval_seconds=5,
        max_frames_per_video=None,
        include_video=False,
        pdf_dir=DEFAULT_PDF_DIR,
    )


def test_default_pdf_dir_is_pdf_folder_in_project_root():
    from pathlib import Path

    assert Path(DEFAULT_PDF_DIR) == Path(__file__).resolve().parent.parent / "pdf"


def test_process_video_replaces_guessed_title_for_kaltura(tmp_path):
    from aicc_demo.export import _process_video

    block = {"label": "video", "title": "Analysis", "title_is_guess": True,
             "media": {"type": "kaltura", "url": "kaltura:1:1_a", "media_key": "kaltura-1_a"}}

    with patch("aicc_demo.export.video_title", return_value="RAM Model Example - M1L1S8"), \
         patch("aicc_demo.export.get_transcript", return_value=[]), \
         patch("aicc_demo.export._download_video", return_value=None):
        _process_video(block, str(tmp_path), 5, 15)

    assert block["title"] == "RAM Model Example - M1L1S8"


def test_process_video_keeps_title_rise_gave(tmp_path):
    from aicc_demo.export import _process_video

    block = {"label": "video", "title": "Needles", "title_is_guess": False,
             "media": {"type": "youtube", "url": "https://youtu.be/x", "media_key": "x"}}

    with patch("aicc_demo.export.video_title") as mock_title, \
         patch("aicc_demo.export.get_transcript", return_value=[]), \
         patch("aicc_demo.export._download_video", return_value=None):
        _process_video(block, str(tmp_path), 5, 15)

    mock_title.assert_not_called()
    assert block["title"] == "Needles"


def test_pick_frames_adds_frames_whose_text_changed_on_a_static_slide():
    frames = [f"f{i:02d}" for i in range(12)]  # one frame per 5 s, 60 s
    text = {f: "Goal: 7n^2 + 19n - 4444 = O(n^2)" for f in frames}
    text.update({f: "Goal: 7n^2 + 19n - 4444 = O(n^2)\nf(n) <= 26 n^2 for all n >= 1" for f in frames[6:]})
    read = []

    kept, texts = pick_frames(frames, ["f00"], lambda f: read.append(f) or text[f], interval_seconds=5)

    assert kept == ["f00", "f06"]  # f06 checked (every 30 s) and its text changed
    assert texts["f06"].endswith("n >= 1")
    assert set(read) == {"f00", "f06", "f11"}  # only distinct + every 6th + last frame are read


def test_pick_frames_skips_unchanged_text_and_blank_frames():
    frames = [f"f{i}" for i in range(7)]
    kept, _ = pick_frames(frames, ["f0"], lambda f: "" if f == "f6" else "same slide text", interval_seconds=5)
    assert kept == ["f0"]


def _image_block(url, lesson="L"):
    return {"label": "image", "media": {"url": url, "lesson_title": lesson}}


def test_process_image_drops_rise_default_by_content_and_repeats(tmp_path):
    import shutil
    from PIL import Image
    from aicc_demo.export import _process_image

    renamed_default = tmp_path / "header-photo.jpg"  # Rise default under a new name
    shutil.copy(Path(__file__).parent / "fixtures" / "rise_default_mountains.jpg", renamed_default)
    real = tmp_path / "diagram.png"
    Image.new("RGB", (40, 40), "navy").save(real)
    repeat = tmp_path / "diagram-copy.png"
    shutil.copy(real, repeat)
    files = {"a": str(renamed_default), "b": str(real), "c": str(repeat)}
    seen = {}

    blocks = [_image_block("a"), _image_block("b", "Intro"), _image_block("c", "Big-Oh")]
    with patch("aicc_demo.export._download_file_directly", side_effect=lambda url, d: files[url]), \
         patch("aicc_demo.export.ocr_image", return_value="") as mock_ocr:
        for block in blocks:
            _process_image(block, str(tmp_path), seen)

    assert blocks[0]["skip_reason"] == "Rise placeholder image"
    assert "skip_reason" not in blocks[1]
    assert blocks[2]["skip_reason"] == "same image as Intro"
    assert mock_ocr.call_count == 1  # only the real, first-seen image is OCR'd


def test_failed_video_is_reported_as_a_problem_not_silently_done(tmp_path):
    from aicc_demo.export import _process_video

    block = {"label": "video", "title": "Needle Parts",
             "media": {"type": "youtube", "url": "https://www.youtube.com/watch?v=abc12345678", "media_key": "abc12345678"}}
    with patch("aicc_demo.export.get_transcript", side_effect=RuntimeError("blocked")), \
         patch("aicc_demo.export._download_video", return_value=None):
        _process_video(block, str(tmp_path), 5, 15)

    assert block["problem"].startswith("Needle Parts: no transcript, no frames")
    assert "download blocked" in block["problem"]


def test_video_without_speech_is_not_a_problem(tmp_path):
    from aicc_demo.export import _process_video

    frame = str(tmp_path / "frame_0001.jpg")
    block = {"label": "video", "title": "Music only",
             "media": {"type": "articulate_video", "url": "https://a/x.mp4"}}
    with patch("aicc_demo.export.get_transcript", return_value=[]), \
         patch("aicc_demo.export._download_video", return_value="/fake.mp4"), \
         patch("aicc_demo.export.extract_frames", return_value=[frame]), \
         patch("aicc_demo.export.select_keyframes", return_value=[frame]), \
         patch("aicc_demo.export.ocr_image", return_value=""):
        _process_video(block, str(tmp_path), 5, 15)

    assert block["problem"] is None


def test_export_course_returns_problems(tmp_path):
    def fail_video(block, *args):
        block["problem"] = "Knot video: no frames"

    with patch("aicc_demo.sources.fetch_course_json", return_value=RAW_COURSE), \
         patch("aicc_demo.export._process_video", side_effect=fail_video), \
         patch("aicc_demo.export.render_course_pdf", side_effect=lambda course, path: path):
        outputs = export_course("9enP3jMLBp-wenr5LIa0R", output_dir=str(tmp_path), pdf_dir=str(tmp_path / "pdf"))

    assert outputs["problems"] == ["Knot video: no frames"]


def test_skip_youtube_leaves_youtube_videos_out_with_a_problem(tmp_path):
    course = {"title": "Mixed", "lessons": [{"title": "L1", "label": "title", "blocks": [
        {"label": "video", "title": "Intro", "media": {"type": "youtube", "url": "https://youtu.be/abcdefghijk"}},
        {"label": "video", "title": "Lab", "media": {"type": "kaltura", "url": "kaltura:1:1_abc"}},
    ]}]}
    source = type("S", (), {"kind": "share", "location": "x", "course_json": {}, "asset_url": staticmethod(lambda k: k)})()
    processed = []

    with patch("aicc_demo.export.load_course", return_value=source), \
         patch("aicc_demo.export.extract_course", return_value=course), \
         patch("aicc_demo.export._process_video", side_effect=lambda block, *a: processed.append(block["title"])), \
         patch("aicc_demo.export.render_course_pdf", side_effect=lambda course, path: path):
        outputs = export_course("x", output_dir=str(tmp_path), pdf_dir=str(tmp_path / "pdf"), skip_youtube=True)

    assert processed == ["Lab"]
    assert outputs["problems"] == ["Intro: YouTube video skipped: local runner was offline"]
