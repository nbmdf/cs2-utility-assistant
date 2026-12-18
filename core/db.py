"""SQLite 資料存取。道具資料以 data/utilities.json 為主，收藏與戰術組合只存在資料庫。"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .config import DB_PATH, JSON_PATH, UTILITY_FIELDS

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilities (
    id            TEXT PRIMARY KEY,
    map           TEXT NOT NULL,
    side          TEXT NOT NULL,
    area          TEXT NOT NULL,
    type          TEXT NOT NULL,
    name          TEXT NOT NULL,
    target        TEXT,
    start_desc    TEXT,
    aim_desc      TEXT,
    throw_type    TEXT,
    setpos        TEXT,
    setang        TEXT,
    img_start     TEXT,
    img_aim       TEXT,
    img_land      TEXT,
    video_url     TEXT,
    source        TEXT,
    verified      INTEGER NOT NULL DEFAULT 0,
    verified_date TEXT,
    notes         TEXT,
    land_setpos   TEXT
);

CREATE TABLE IF NOT EXISTS favorites (
    utility_id TEXT PRIMARY KEY REFERENCES utilities(id) ON DELETE CASCADE,
    added_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tactics (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    map         TEXT NOT NULL,
    side        TEXT NOT NULL,
    area        TEXT,
    description TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tactic_items (
    tactic_id  INTEGER NOT NULL REFERENCES tactics(id) ON DELETE CASCADE,
    utility_id TEXT    NOT NULL REFERENCES utilities(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,
    PRIMARY KEY (tactic_id, utility_id)
);
"""


def _now():
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrate(conn):
    """舊版資料庫補上新欄位。"""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(utilities)")}
    if "land_setpos" not in cols:
        conn.execute("ALTER TABLE utilities ADD COLUMN land_setpos TEXT")


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)


# ---------- JSON <-> SQLite ----------

def load_json():
    if not JSON_PATH.exists():
        return []
    with open(JSON_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_json(items):
    JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
        f.write("\n")


def upsert_utility(conn, item):
    row = {k: item.get(k) for k in UTILITY_FIELDS}
    row["verified"] = 1 if row.get("verified") else 0
    cols = ", ".join(UTILITY_FIELDS)
    marks = ", ".join(f":{k}" for k in UTILITY_FIELDS)
    updates = ", ".join(f"{k}=excluded.{k}" for k in UTILITY_FIELDS if k != "id")
    conn.execute(
        f"INSERT INTO utilities ({cols}) VALUES ({marks}) "
        f"ON CONFLICT(id) DO UPDATE SET {updates}",
        row,
    )


def import_from_json(prune=False):
    """把 JSON 匯入資料庫。prune=True 時會刪掉 JSON 裡已不存在的道具。回傳 (匯入筆數, 刪除筆數)。"""
    items = load_json()
    ids = [it["id"] for it in items]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError(f"JSON 內有重複的 id：{dup}")
    removed = 0
    with connect() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        for it in items:
            upsert_utility(conn, it)
        if prune:
            existing = [r["id"] for r in conn.execute("SELECT id FROM utilities")]
            stale = [i for i in existing if i not in set(ids)]
            for i in stale:
                conn.execute("DELETE FROM utilities WHERE id = ?", (i,))
            removed = len(stale)
    return len(items), removed


def ensure_ready():
    """啟動時呼叫：建表，資料庫沒有道具時自動從 JSON 匯入。"""
    init_db()
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM utilities").fetchone()[0]
    if count == 0:
        import_from_json()


def add_utility(item):
    """新增道具：同時寫入 JSON 與資料庫。"""
    items = load_json()
    if any(it["id"] == item["id"] for it in items):
        raise ValueError(f"id 已存在：{item['id']}")
    items.append({k: item.get(k) for k in UTILITY_FIELDS})
    save_json(items)
    with connect() as conn:
        upsert_utility(conn, item)


def update_utility(item):
    """修改既有道具：同時更新 JSON 與資料庫（id 不變）。"""
    items = load_json()
    for i, it in enumerate(items):
        if it["id"] == item["id"]:
            items[i] = {k: item.get(k) for k in UTILITY_FIELDS}
            break
    else:
        raise ValueError(f"找不到道具：{item['id']}")
    save_json(items)
    with connect() as conn:
        upsert_utility(conn, item)


def delete_utility(uid):
    """刪除道具：從 JSON 與資料庫移除（收藏、戰術裡的這個道具會一併移除）。回傳被刪的資料。"""
    items = load_json()
    removed = next((it for it in items if it["id"] == uid), None)
    save_json([it for it in items if it["id"] != uid])
    with connect() as conn:
        conn.execute("DELETE FROM utilities WHERE id = ?", (uid,))
        for (tid,) in conn.execute("SELECT id FROM tactics").fetchall():
            _renumber(conn, tid)
    return removed


def next_utility_id(map_key, side, utype):
    prefix = f"{map_key}-{side.lower()}-{utype}-"
    used = {it["id"] for it in load_json()}
    n = 1
    while f"{prefix}{n:03d}" in used:
        n += 1
    return f"{prefix}{n:03d}"


# ---------- 查詢 ----------

def search_utilities(map_name, sides=None, areas=None, types=None,
                     keyword="", verified_only=False):
    sql = "SELECT * FROM utilities WHERE map = ?"
    args = [map_name]
    for col, values in (("side", sides), ("area", areas), ("type", types)):
        if values:
            sql += f" AND {col} IN ({','.join('?' * len(values))})"
            args += list(values)
    if verified_only:
        sql += " AND verified = 1"
    kw = (keyword or "").strip()
    if kw:
        sql += (" AND (name LIKE ? OR target LIKE ? OR start_desc LIKE ?"
                " OR aim_desc LIKE ? OR notes LIKE ?)")
        args += [f"%{kw}%"] * 5
    sql += " ORDER BY side, area, type, name"
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, args)]


def get_utility(uid):
    with connect() as conn:
        r = conn.execute("SELECT * FROM utilities WHERE id = ?", (uid,)).fetchone()
        return dict(r) if r else None


def all_utilities(map_name):
    return search_utilities(map_name)


# ---------- 收藏 ----------

def favorite_ids():
    with connect() as conn:
        return {r[0] for r in conn.execute("SELECT utility_id FROM favorites")}


def toggle_favorite(uid):
    with connect() as conn:
        hit = conn.execute("SELECT 1 FROM favorites WHERE utility_id = ?", (uid,)).fetchone()
        if hit:
            conn.execute("DELETE FROM favorites WHERE utility_id = ?", (uid,))
            return False
        conn.execute("INSERT INTO favorites VALUES (?, ?)", (uid, _now()))
        return True


def list_favorites():
    with connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT u.* FROM favorites f JOIN utilities u ON u.id = f.utility_id "
            "ORDER BY f.added_at DESC")]


# ---------- 戰術組合 ----------

def create_tactic(name, map_name, side, area, description):
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO tactics (name, map, side, area, description, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (name, map_name, side, area, description, _now()))
        return cur.lastrowid


def delete_tactic(tid):
    with connect() as conn:
        conn.execute("DELETE FROM tactics WHERE id = ?", (tid,))


def list_tactics(map_name):
    with connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM tactics WHERE map = ? ORDER BY created_at DESC", (map_name,))]


def tactic_items(tid):
    with connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT u.*, ti.position FROM tactic_items ti "
            "JOIN utilities u ON u.id = ti.utility_id "
            "WHERE ti.tactic_id = ? ORDER BY ti.position", (tid,))]


def add_to_tactic(tid, uid):
    """加入戰術（排在最後）。已在戰術內則回傳 False。"""
    with connect() as conn:
        if conn.execute("SELECT 1 FROM tactic_items WHERE tactic_id=? AND utility_id=?",
                        (tid, uid)).fetchone():
            return False
        pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM tactic_items "
                           "WHERE tactic_id = ?", (tid,)).fetchone()[0]
        conn.execute("INSERT INTO tactic_items VALUES (?, ?, ?)", (tid, uid, pos))
        return True


def remove_from_tactic(tid, uid):
    with connect() as conn:
        conn.execute("DELETE FROM tactic_items WHERE tactic_id=? AND utility_id=?", (tid, uid))
        _renumber(conn, tid)


def move_in_tactic(tid, uid, delta):
    """delta = -1 往前、+1 往後。"""
    with connect() as conn:
        order = [r[0] for r in conn.execute(
            "SELECT utility_id FROM tactic_items WHERE tactic_id=? ORDER BY position", (tid,))]
        i = order.index(uid)
        j = i + delta
        if 0 <= j < len(order):
            order[i], order[j] = order[j], order[i]
            for pos, u in enumerate(order, start=1):
                conn.execute("UPDATE tactic_items SET position=? WHERE tactic_id=? AND utility_id=?",
                             (pos, tid, u))


def _renumber(conn, tid):
    order = [r[0] for r in conn.execute(
        "SELECT utility_id FROM tactic_items WHERE tactic_id=? ORDER BY position", (tid,))]
    for pos, u in enumerate(order, start=1):
        conn.execute("UPDATE tactic_items SET position=? WHERE tactic_id=? AND utility_id=?",
                     (pos, tid, u))
