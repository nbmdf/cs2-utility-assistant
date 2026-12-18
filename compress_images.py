"""把 assets/images 裡還不是 JPG 的截圖壓縮成 JPG，並更新 data/utilities.json 裡的路徑。

用法：python compress_images.py
（新上傳的截圖已經會自動壓縮，這支只是用來處理舊檔案。）
"""
from core import db
from core.config import ROOT
from core.images import compress

FIELDS = ("img_start", "img_aim", "img_land")


def main():
    items = db.load_json()
    before = after = 0
    changed = 0
    for it in items:
        for f in FIELDS:
            rel = it.get(f)
            if not rel or rel.lower().endswith(".jpg"):
                continue
            src = ROOT / rel
            if not src.exists():
                print(f"找不到，略過：{rel}")
                continue
            dest = src.with_suffix(".jpg")
            compress(src, dest)
            before += src.stat().st_size
            after += dest.stat().st_size
            src.unlink()
            it[f] = dest.relative_to(ROOT).as_posix()
            changed += 1
    if changed:
        db.save_json(items)
        db.import_from_json()
    print(f"壓縮 {changed} 張：{before / 1e6:.1f} MB → {after / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
