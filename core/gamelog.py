"""讀取 CS2 的 console.log（啟動選項加 -condebug 後產生），找出所有 getpos 輸出。

遊戲裡每打一次 getpos，控制台會印出一行 setpos ...;setang ...，
這個模組把它們依序列出來，讓網頁可以配成「投擲點＋落點」。
"""
import json
import re
from pathlib import Path

from .config import DATA_DIR
from .getpos import _PATTERN, _fmt

SETTINGS_JSON = DATA_DIR / "settings.json"
CS2_SUBDIR = Path("steamapps/common/Counter-Strike Global Offensive/game/csgo")


# ---------- 設定（console.log 路徑、略過的紀錄） ----------

def load_settings():
    if SETTINGS_JSON.exists():
        with open(SETTINGS_JSON, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_settings(settings):
    SETTINGS_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_JSON, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
        f.write("\n")


# ---------- 找出 console.log 的位置 ----------

def _steam_libraries():
    """從登錄檔找 Steam，再從 libraryfolders.vdf 找所有遊戲庫。"""
    libs = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
    except (ImportError, OSError):   # 非 Windows（例如雲端部署）沒有 winreg
        return libs
    libs.append(steam)
    vdf = steam / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        text = vdf.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'"path"\s+"([^"]+)"', text):
            libs.append(Path(m.group(1).replace("\\\\", "\\")))
    return libs


def find_console_log():
    """回傳 CS2 的 console.log 預期位置（檔案不一定已經存在）；找不到 CS2 時回傳 None。"""
    for lib in _steam_libraries():
        game = lib / CS2_SUBDIR
        if game.is_dir():
            return game / "console.log"
    return None


# ---------- 解析 ----------

def parse_log_text(text):
    """從 log 文字中找出所有 getpos 輸出，依出現順序回傳。"""
    captures = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        m = _PATTERN.search(line)
        if not m:
            continue
        g = m.groups()
        setpos, setang = _fmt(g[:3]), _fmt(g[3:])
        captures.append({
            "n": len(captures) + 1,
            "line": line_no,
            "prefix": line[:m.start()].strip(),   # 若 log 有時間戳記會在這裡
            "setpos": setpos,
            "setang": setang,
            "key": f"{setpos}|{setang}",
        })
    return captures


def read_captures(path):
    """讀取 console.log。回傳 (captures, 錯誤訊息)。"""
    path = Path(path)
    if not path.exists():
        return [], f"找不到檔案：{path}"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return [], f"無法讀取檔案：{e}"
    return parse_log_text(text), None


def mark_status(captures, utilities, ignored):
    """標記每筆紀錄的狀態：throw（已當投擲點）、land（已當落點）、ignored、new。"""
    throws = {u["setpos"] for u in utilities if u.get("setpos")}
    lands = {u["land_setpos"] for u in utilities if u.get("land_setpos")}
    ignored = set(ignored or [])
    for c in captures:
        if c["setpos"] in throws:
            c["status"] = "throw"
        elif c["setpos"] in lands:
            c["status"] = "land"
        elif c["key"] in ignored:
            c["status"] = "ignored"
        else:
            c["status"] = "new"
    return captures
