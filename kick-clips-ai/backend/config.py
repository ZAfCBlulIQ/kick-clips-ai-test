import os
import sys

# المسار الأساسي للمشروع
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))

# Python المدمج داخل المشروع
PYTHON_PATH = os.path.join(PROJECT_DIR, "python", "python.exe")

# ffmpeg داخل المشروع
FFMPEG_PATH = os.path.join(PROJECT_DIR, "ffmpeg", "bin", "ffmpeg.exe")
FFPROBE_PATH = os.path.join(PROJECT_DIR, "ffmpeg", "bin", "ffprobe.exe")

# فرض ffmpeg على كل المكتبات
os.environ["IMAGEIO_FFMPEG_EXE"] = FFMPEG_PATH
os.environ["FFMPEG_BINARY"] = FFMPEG_PATH