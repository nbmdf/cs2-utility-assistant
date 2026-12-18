"""專案共用設定：路徑、地圖與選項清單。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "cs2_utility.db"
JSON_PATH = DATA_DIR / "utilities.json"
IMAGE_DIR = ROOT / "assets" / "images"

# 第一版只做一張地圖
MAP_NAME = "Cache"
MAP_KEY = "cache"

SIDES = {"T": "T 方（進攻）", "CT": "CT 方（防守）"}

AREAS = ["A 區", "B 區", "中路"]

UTILITY_TYPES = {
    "smoke": "煙霧彈 Smoke",
    "flash": "閃光彈 Flash",
    "molotov": "燃燒彈 Molotov",
    "he": "手榴彈 HE",
}

THROW_TYPES = [
    "左鍵",
    "右鍵",
    "左右鍵",
    "跳投",
    "跑投",
    "跑跳投",
    "走路投",
    "蹲下投",
]

# JSON 每筆道具的欄位（也是 utilities 資料表欄位）
UTILITY_FIELDS = [
    "id", "map", "side", "area", "type", "name", "target",
    "start_desc", "aim_desc", "throw_type", "setpos", "setang",
    "img_start", "img_aim", "img_land", "video_url", "source",
    "verified", "verified_date", "notes", "land_setpos",
]

# 雷達圖設定檔與圖片資料夾
RADAR_JSON = DATA_DIR / "radar.json"
RADAR_DIR = ROOT / "assets" / "radar"

# 雷達上的顏色
TYPE_COLORS = {
    "smoke": "#cfd8dc",
    "flash": "#fff176",
    "molotov": "#ff7043",
    "he": "#81c784",
}
SIDE_COLORS = {"T": "#ffb74d", "CT": "#64b5f6"}
