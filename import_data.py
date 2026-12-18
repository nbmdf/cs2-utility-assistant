"""把 data/utilities.json 匯入 SQLite。

用法：
    python import_data.py          # 新增或更新 JSON 內的道具
    python import_data.py --prune  # 另外刪除 JSON 裡已經不存在的道具
直接改 JSON 之後執行這支程式即可同步。收藏與戰術組合不會被清掉（除非對應的道具被 prune）。
"""
import sys

from core.db import import_from_json

if __name__ == "__main__":
    prune = "--prune" in sys.argv
    n, removed = import_from_json(prune=prune)
    print(f"已匯入 {n} 筆道具" + (f"，刪除 {removed} 筆" if prune else ""))
