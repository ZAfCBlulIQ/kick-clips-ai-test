"""
ملاحظة:
هذا ملف "قالب" فقط. التطبيق الحالي مصمم لمعالجة ملفات فيديو محلية.
إذا أردت لاحقًا دعم إدخال m3u8/URL بشكل قانوني (بصلاحية منك)،
تقدر تضيف هنا منطق التحميل ثم ترجع مسار الملف النهائي.
"""

from typing import Optional

def download_to_file(url: str, output_path: str) -> Optional[str]:
    # اتركه فارغًا عمدًا
    return None