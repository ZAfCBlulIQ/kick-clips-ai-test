import cv2
import numpy as np
from typing import List

def _map_sensitivity_to_threshold(sensitivity: int) -> float:
    """
    sensitivity: 1..100 (الأكبر = أكثر حساسية = threshold أقل)
    نحوله إلى threshold لمتوسط الفرق بين الفريمات.
    """
    s = max(1, min(100, int(sensitivity)))
    # نطاق عملي: 8.0 (حساس جدًا) .. 35.0 (أقل حساسية)
    return 35.0 - (s - 1) * (27.0 / 99.0)

def detect_scene_cuts(
    input_path: str,
    duration_sec: float,
    min_len_sec: float = 12.0,
    max_len_sec: float = 60.0,
    sensitivity: int = 35
) -> List[float]:
    """
    تحليل محلي بسيط: يلتقط فريم كل N من الفريمات ويقيس فرق الصورة.
    يرجع قائمة timestamps (بالثواني) لمواضع القصّ.
    """
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise RuntimeError("تعذر فتح الفيديو (OpenCV).")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 30.0

    # نأخذ عيّنة كل 0.5 ثانية تقريبًا
    sample_every = int(max(1, round(fps * 0.5)))

    threshold = _map_sensitivity_to_threshold(sensitivity)

    prev = None
    frame_idx = 0
    last_cut_t = 0.0
    proposed_cuts: List[float] = []

    def should_force_cut(t: float) -> bool:
        return (t - last_cut_t) >= max_len_sec

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % sample_every != 0:
            frame_idx += 1
            continue

        t = frame_idx / fps

        # أوقف التحليل لو تجاوزنا المدة (احتياط)
        if duration_sec and t > duration_sec + 1.0:
            break

        small = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        if prev is not None:
            diff = cv2.absdiff(gray, prev)
            score = float(np.mean(diff))

            # شرط القص: فرق كبير + احترام أقل مدة
            if (score >= threshold and (t - last_cut_t) >= min_len_sec) or should_force_cut(t):
                proposed_cuts.append(t)
                last_cut_t = t

        prev = gray
        frame_idx += 1

    cap.release()

    # تنظيف: احذف قصّات قريبة جدًا
    cleaned: List[float] = []
    for c in proposed_cuts:
        if not cleaned or (c - cleaned[-1]) >= max(1.0, min_len_sec * 0.5):
            cleaned.append(c)

    return cleaned