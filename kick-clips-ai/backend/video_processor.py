import os
import json
import subprocess
from typing import List, Tuple

from flask import Flask, request, jsonify
from flask_cors import CORS

from ai_analyzer import detect_scene_cuts
from config import FFMPEG_PATH, FFPROBE_PATH   # ✅ مهم

APP_HOST = "127.0.0.1"
APP_PORT = 8765

app = Flask(__name__)
CORS(app)

# -------------------------
# أدوات مساعدة
# -------------------------

def _run(cmd: List[str]) -> Tuple[int, str]:
    p = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )
    return p.returncode, p.stdout

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

# -------------------------
# ffprobe
# -------------------------

def ffprobe_duration_sec(input_path: str) -> float:
    cmd = [
        FFPROBE_PATH, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        input_path
    ]

    code, out = _run(cmd)
    if code != 0:
        raise RuntimeError("ffprobe فشل. تأكد أن ffprobe موجود داخل المشروع.")

    try:
        return float(out.strip())
    except ValueError:
        raise RuntimeError("تعذر قراءة مدة الفيديو.")

# -------------------------
# تقسيم ثابت
# -------------------------

def split_fixed(input_path: str, output_dir: str, prefix: str, clip_seconds: int) -> str:
    ensure_dir(output_dir)

    out_pattern = os.path.join(output_dir, f"{prefix}_%04d.mp4")

    cmd = [
        FFMPEG_PATH, "-hide_banner", "-y",
        "-i", input_path,
        "-c", "copy",
        "-map", "0",
        "-f", "segment",
        "-segment_time", str(clip_seconds),
        "-reset_timestamps", "1",
        out_pattern
    ]

    code, out = _run(cmd)
    if code != 0:
        raise RuntimeError("ffmpeg فشل أثناء التقسيم الثابت.\n" + out)

    return out

# -------------------------
# تقسيم حسب التوقيت
# -------------------------

def cut_by_timestamps(
    input_path: str,
    output_dir: str,
    prefix: str,
    segments: List[Tuple[float, float]]
) -> str:

    ensure_dir(output_dir)
    details = []

    for i, (ss, to) in enumerate(segments):
        out_file = os.path.join(output_dir, f"{prefix}_{i:04d}.mp4")

        cmd = [
            FFMPEG_PATH, "-hide_banner", "-y",
            "-ss", f"{ss:.3f}",
            "-to", f"{to:.3f}",
            "-i", input_path,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "160k",
            out_file
        ]

        code, out = _run(cmd)
        if code != 0:
            raise RuntimeError(f"ffmpeg فشل في المقطع {i}.\n" + out)

        details.append(
            f"[{i:04d}] {ss:.2f}s -> {to:.2f}s => {os.path.basename(out_file)}"
        )

    return "\n".join(details)

# -------------------------
# عدّ المقاطع
# -------------------------

def count_mp4(output_dir: str, prefix: str) -> int:
    if not os.path.isdir(output_dir):
        return 0

    return sum(
        1 for f in os.listdir(output_dir)
        if f.lower().endswith(".mp4") and f.startswith(prefix + "_")
    )

# -------------------------
# API
# -------------------------

@app.get("/health")
def health():
    return jsonify({"status": "OK"})

@app.post("/analyze")
def analyze():
    data = request.get_json(force=True, silent=True) or {}
    input_path = (data.get("input_path") or "").strip()

    if not input_path or not os.path.isfile(input_path):
        return jsonify({"error": "مسار الفيديو غير صحيح."}), 400

    try:
        dur = ffprobe_duration_sec(input_path)
        return jsonify({
            "duration_sec": dur,
            "suggest_fixed_30s_count": max(1, round(dur / 30.0)),
            "note": "التقسيم الثابت هو الأسرع للفيديوهات الطويلة."
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.post("/split")
def split():
    data = request.get_json(force=True, silent=True) or {}

    input_path = (data.get("input_path") or "").strip()
    output_dir = (data.get("output_dir") or "").strip()
    prefix = (data.get("name_prefix") or "kick_clip").strip()
    mode = (data.get("mode") or "").strip()

    if not input_path or not os.path.isfile(input_path):
        return jsonify({"error": "مسار الفيديو غير صحيح."}), 400
    if not output_dir:
        return jsonify({"error": "مجلد الإخراج مطلوب."}), 400
    if mode not in ("fixed", "scenes"):
        return jsonify({"error": "mode غير صالح."}), 400

    try:
        if mode == "fixed":
            clip_seconds = int(data.get("clip_seconds") or 30)
            if clip_seconds < 5:
                return jsonify({"error": "clip_seconds يجب >= 5"}), 400

            details = split_fixed(input_path, output_dir, prefix, clip_seconds)
            clips_count = count_mp4(output_dir, prefix)

            return jsonify({
                "ok": True,
                "mode": "fixed",
                "clips_count": clips_count,
                "output_dir": output_dir,
                "details": details[-1500:]
            })

        # scenes
        min_len = float(data.get("min_len") or 12)
        max_len = float(data.get("max_len") or 60)
        sens = int(data.get("scene_sensitivity") or 35)

        dur = ffprobe_duration_sec(input_path)

        cuts = detect_scene_cuts(
            input_path=input_path,
            duration_sec=dur,
            min_len_sec=min_len,
            max_len_sec=max_len,
            sensitivity=sens
        )

        segments = []
        last = 0.0
        for c in cuts:
            if c - last >= min_len:
                segments.append((last, c))
                last = c

        if dur - last >= 2.0:
            segments.append((last, dur))

        if not segments:
            segments = [(0.0, min(dur, max_len))]

        details = cut_by_timestamps(input_path, output_dir, prefix, segments)

        return jsonify({
            "ok": True,
            "mode": "scenes",
            "clips_count": len(segments),
            "output_dir": output_dir,
            "details": details
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -------------------------
# تشغيل السيرفر
# -------------------------

if __name__ == "__main__":
    app.run(host=APP_HOST, port=APP_PORT, debug=False)