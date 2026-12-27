"""Local web server. Only listens on 127.0.0.1, so files never leave the computer."""

import json
import os
import shutil
import tempfile
import threading
from pathlib import Path

from flask import Flask, after_this_request, jsonify, request, send_file
from werkzeug.utils import secure_filename

from . import __version__, kdp
from .convert import (INPUT_FORMATS, LIBREOFFICE_INPUTS, LIBREOFFICE_OUTPUTS, OUTPUT_FORMATS,
                      ConversionError, convert, find_libreoffice)
from .trim_sizes import TRIM_SIZES, resolve

STATIC = Path(__file__).parent / "static"

app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB


def _float(name: str, default: float | None = None) -> float | None:
    value = request.form.get(name, "").strip()
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        raise ConversionError(f"'{value}' isn't a number.")


@app.get("/")
def index():
    return send_file(STATIC / "index.html")


@app.get("/api/info")
def info():
    return jsonify(
        version=__version__,
        libreoffice=find_libreoffice() is not None,
        inputs=sorted(INPUT_FORMATS),
        outputs=sorted(OUTPUT_FORMATS),
        libreoffice_inputs=sorted(LIBREOFFICE_INPUTS),
        libreoffice_outputs=sorted(LIBREOFFICE_OUTPUTS),
        trim_sizes=[{"id": k, "label": v["label"], "size": v["size"]} for k, v in TRIM_SIZES.items()],
        papers=[{"id": k, "label": v["label"]} for k, v in kdp.PAPER.items()],
    )


@app.post("/api/cover")
def cover():
    try:
        size = resolve(request.form.get("trim", "6x9"), _float("width"), _float("height"))
        if size is None:
            raise ValueError("Pick a trim size.")
        pages = int(_float("pages") or 0)
        if pages < 1:
            raise ValueError("Enter how many pages your book has.")
        paper = request.form.get("paper", "white")
        result = kdp.cover_size(size, pages, paper)
        result["problems"] = [p for p in kdp.check(size, pages, kdp.MIN_OUTSIDE_MARGIN, paper)]
        return jsonify(result)
    except (ConversionError, ValueError) as e:
        return jsonify(error=str(e)), 400


@app.post("/api/convert")
def convert_file():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return jsonify(error="Please choose a file."), 400

    workdir = Path(tempfile.mkdtemp(prefix="trimdoc-"))

    @after_this_request
    def cleanup(response):
        response.call_on_close(lambda: shutil.rmtree(workdir, ignore_errors=True))
        return response

    try:
        name = secure_filename(upload.filename) or "document"
        src = workdir / "in" / name
        src.parent.mkdir()
        upload.save(src)

        size = resolve(request.form.get("trim", "original"), _float("width"), _float("height"))
        target = request.form.get("format", "docx")
        out, report = convert(src, target, size, _float("margin", 0.75), _float("gutter", 0.0), workdir,
                              platform=request.form.get("platform") or None,
                              paper=request.form.get("paper", "white"))
    except (ConversionError, ValueError) as e:
        return jsonify(error=str(e)), 400
    except Exception as e:  # keep the app alive and tell the user something useful
        app.logger.exception("Conversion failed")
        return jsonify(error=f"Something went wrong: {e}"), 500

    response = send_file(out, as_attachment=True, download_name=f"{Path(name).stem}.{target}")
    if report:
        response.headers["X-TrimDoc-Report"] = json.dumps(report)
    return response


@app.post("/api/quit")
def quit_app():
    threading.Timer(0.5, os._exit, [0]).start()
    return jsonify(ok=True)
