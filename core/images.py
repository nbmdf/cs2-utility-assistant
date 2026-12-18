"""儲存使用者上傳的道具截圖（自動壓縮成 JPG）。"""
from pathlib import Path

from PIL import Image

from .config import IMAGE_DIR, MAP_KEY, ROOT

MAX_WIDTH = 1920     # 遊戲截圖縮到這個寬度就足夠清楚
JPEG_QUALITY = 85


def compress(src, dest):
    """把圖片（檔案路徑或檔案物件）縮小並存成 JPG。"""
    with Image.open(src) as im:
        im = im.convert("RGB")
        if im.width > MAX_WIDTH:
            im = im.resize((MAX_WIDTH, round(im.height * MAX_WIDTH / im.width)),
                           Image.LANCZOS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)


def save_upload(upload, uid, kind):
    """把 Streamlit 上傳的檔案壓縮後存成 assets/images/<map>/<id>_<kind>.jpg，回傳相對路徑。"""
    if upload is None:
        return None
    path = IMAGE_DIR / MAP_KEY / f"{uid}_{kind}.jpg"
    compress(upload, path)
    return path.relative_to(ROOT).as_posix()


def delete_file(rel_path):
    """刪除 assets 底下的截圖檔（只處理專案內的路徑）。"""
    if not rel_path:
        return
    path = (ROOT / rel_path).resolve()
    if IMAGE_DIR.resolve() in path.parents and path.is_file():
        path.unlink()
