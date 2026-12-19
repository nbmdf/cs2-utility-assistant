"""簡單自我檢查：python -m tests.test_core（使用暫存資料庫，不動到正式資料）。"""
import json
import tempfile
from pathlib import Path

from core import config, db
from core.getpos import parse_getpos, teleport_command


def test_getpos():
    raw = "setpos -1234.500000 567.800000 -100.000000;setang -12.300000 45.600000 0.000000"
    assert parse_getpos(raw) == ("-1234.50 567.80 -100.00", "-12.30 45.60 0.00")
    assert parse_getpos("  ] getpos\n" + raw + "\n")[0] == "-1234.50 567.80 -100.00"
    assert parse_getpos("setpos 1 2 3; setang 4 5 6") == ("1.00 2.00 3.00", "4.00 5.00 6.00")
    assert parse_getpos("hello") == (None, None)
    assert parse_getpos("") == (None, None)
    assert teleport_command("1.00 2.00 3.00", "4.00 5.00 6.00") == \
        "setpos 1.00 2.00 3.00;setang 4.00 5.00 6.00"


def test_db():
    tmp = Path(tempfile.mkdtemp())
    db.DB_PATH = tmp / "t.db"
    db.JSON_PATH = tmp / "t.json"
    db.save_json([])
    db.init_db()

    base = dict(map="Cache", area="A 區", target=None, start_desc="s", aim_desc="a",
                throw_type="跳投", setpos=None, setang=None, img_start=None, img_aim=None,
                img_land=None, video_url=None, source=None, verified=False,
                verified_date=None, notes=None)
    for name, side, typ in [("Highway 煙", "T", "smoke"), ("Squeaky 閃", "T", "flash"),
                            ("B 區火", "CT", "molotov")]:
        uid = db.next_utility_id("cache", side, typ)
        db.add_utility({**base, "id": uid, "name": name, "side": side, "type": typ})

    assert len(db.all_utilities("Cache")) == 3
    assert [u["name"] for u in db.search_utilities("Cache", sides=["T"], types=["smoke"])] == ["Highway 煙"]
    assert len(db.search_utilities("Cache", keyword="Squeaky")) == 1
    assert db.search_utilities("Cache", verified_only=True) == []

    assert db.toggle_favorite("cache-t-smoke-001") is True
    assert db.favorite_ids() == {"cache-t-smoke-001"}

    tid = db.create_tactic("A 快攻", "Cache", "T", "A 區", None)
    assert db.add_to_tactic(tid, "cache-t-smoke-001")
    assert db.add_to_tactic(tid, "cache-t-flash-001")
    assert not db.add_to_tactic(tid, "cache-t-flash-001")
    db.move_in_tactic(tid, "cache-t-flash-001", -1)
    assert [u["id"] for u in db.tactic_items(tid)] == ["cache-t-flash-001", "cache-t-smoke-001"]
    db.remove_from_tactic(tid, "cache-t-flash-001")
    assert [(u["id"], u["position"]) for u in db.tactic_items(tid)] == [("cache-t-smoke-001", 1)]

    # 改 JSON 後重新匯入：收藏保留；prune 會刪掉 JSON 沒有的道具並連帶刪收藏
    items = db.load_json()
    items[0]["name"] = "Highway 煙（改）"
    db.save_json(items[:2])
    assert db.import_from_json() == (2, 0)
    assert db.get_utility("cache-t-smoke-001")["name"] == "Highway 煙（改）"
    assert db.favorite_ids() == {"cache-t-smoke-001"}
    assert db.import_from_json(prune=True) == (2, 1)
    assert db.get_utility("cache-ct-molotov-001") is None

    # 編輯：JSON 和資料庫都要更新，收藏保留
    u = db.get_utility("cache-t-smoke-001")
    db.update_utility({**u, "name": "Highway 煙（編輯）", "land_setpos": "1.00 2.00 3.00"})
    assert db.get_utility("cache-t-smoke-001")["name"] == "Highway 煙（編輯）"
    assert next(i for i in db.load_json() if i["id"] == "cache-t-smoke-001")["land_setpos"] == "1.00 2.00 3.00"
    assert db.favorite_ids() == {"cache-t-smoke-001"}

    # 刪除：JSON、資料庫、收藏、戰術都移除，戰術順序重新編號
    tid2 = db.create_tactic("測試", "Cache", "T", "A 區", None)
    db.add_to_tactic(tid2, "cache-t-smoke-001")
    db.add_to_tactic(tid2, "cache-t-flash-001")
    removed = db.delete_utility("cache-t-smoke-001")
    assert removed["name"] == "Highway 煙（編輯）"
    assert db.get_utility("cache-t-smoke-001") is None
    assert all(i["id"] != "cache-t-smoke-001" for i in db.load_json())
    assert db.favorite_ids() == set()
    assert [(u["id"], u["position"]) for u in db.tactic_items(tid2)] == [("cache-t-flash-001", 1)]


def test_radar():
    from core import radar
    from core.getpos import coords, parse_setpos

    assert parse_setpos("setpos 1 2 3;setang 4 5 6") == "1.00 2.00 3.00"
    assert parse_setpos("setpos -10.5 20 0") == "-10.50 20.00 0.00"
    assert parse_setpos("nope") is None
    assert coords("1.00 2.00 3.00") == (1.0, 2.0, 3.0)
    assert coords(None) is None

    cfg = {"pos_x": -2000.0, "pos_y": 3250.0, "scale": 5.5}
    assert radar.world_to_radar(-2000, 3250, cfg) == (0, 0)
    px, py = radar.world_to_radar(750, 500, cfg)
    assert (round(px), round(py)) == (500, 500)

    # 兩點校正要能反推回原本的參數
    w1, w2 = (-1000.0, 2000.0), (2500.0, -1500.0)
    p1 = radar.world_to_radar(*w1, cfg)
    p2 = radar.world_to_radar(*w2, cfg)
    res = radar.calibrate(w1, p1, w2, p2)
    assert abs(res["pos_x"] - cfg["pos_x"]) < 0.5
    assert abs(res["pos_y"] - cfg["pos_y"]) < 0.5
    assert abs(res["scale"] - cfg["scale"]) < 0.001

    # 同種類且落點相近 → 合併；不同種類 → 分開；沒落點 → missing
    mk = lambda i, t, land: {"id": i, "type": t, "name": i, "target": None, "side": "T",
                             "land_setpos": land, "setpos": "0 0 0"}
    utils = [mk("a", "smoke", "750 500 0"), mk("b", "smoke", "760 510 0"),
             mk("c", "flash", "750 500 0"), mk("d", "smoke", None),
             mk("e", "smoke", "99999 0 0")]
    placed, missing, outside = radar.place(utils, cfg)
    assert [u["id"] for u in missing] == ["d"] and [u["id"] for u in outside] == ["e"]
    clusters = radar.cluster_landings(placed)
    assert sorted(len(c["items"]) for c in clusters) == [1, 2]
    radar.build_figure(cfg, None, clusters, selected=clusters[0],
                       marks=[{"x": 1, "y": 2, "label": "t"}])
    # 非正方形圖片：超出範圍的判斷要用圖片自己的寬高
    placed, _, outside = radar.place([mk("f", "smoke", "750 -1500 0")], cfg, size=(891, 888))
    assert placed and not outside          # 像素 (500, 863) 在 891×888 內
    placed, _, outside = radar.place([mk("g", "smoke", "750 -1900 0")], cfg, size=(891, 888))
    assert outside and not placed          # 像素 (500, 936) 超出 888+20


def test_gamelog():
    from core import gamelog

    log = "\n".join([
        "Loading map de_cache",
        "] getpos",
        "setpos -480.000000 1746.000000 100.031250;setang 5.500000 -90.000000 0.000000",
        "random line",
        "12/19 00:12:34  setpos 582.5 -858.25 0.0;setang 0 0 0",
        "setpos 1 2 3;setang 4 5 6",
    ])
    caps = gamelog.parse_log_text(log)
    assert [c["n"] for c in caps] == [1, 2, 3]
    assert caps[0]["setpos"] == "-480.00 1746.00 100.03" and caps[0]["line"] == 3
    assert caps[1]["prefix"] == "12/19 00:12:34" and caps[1]["setpos"] == "582.50 -858.25 0.00"

    utils = [{"setpos": "-480.00 1746.00 100.03", "land_setpos": "582.50 -858.25 0.00"}]
    gamelog.mark_status(caps, utils, ignored=[caps[2]["key"]])
    assert [c["status"] for c in caps] == ["throw", "land", "ignored"]


def test_images():
    import io

    from PIL import Image

    from core import images

    tmp = Path(tempfile.mkdtemp())
    buf = io.BytesIO()
    Image.new("RGBA", (3840, 2160), (10, 200, 30, 255)).save(buf, "PNG")
    buf.seek(0)
    images.compress(buf, tmp / "out.jpg")
    with Image.open(tmp / "out.jpg") as im:
        assert im.format == "JPEG" and im.size == (1920, 1080)

    # 小圖不放大
    buf = io.BytesIO()
    Image.new("RGB", (320, 240)).save(buf, "PNG")
    buf.seek(0)
    images.compress(buf, tmp / "small.jpg")
    with Image.open(tmp / "small.jpg") as im:
        assert im.size == (320, 240)


def test_coach():
    from core import coach

    def util(uid, side, name):
        return {"id": uid, "side": side, "name": name, "type": "smoke", "area": "A 區"}

    utils = [util("a", "T", "煙一"), util("b", "CT", "守方煙"), util("c", "T", "煙二")]
    seen = {}

    def answer(steps, **extra):
        return json.dumps({"kind": "tactic", "title": "A 快攻", "area": "A 區", "answer": "先煙再進",
                           "steps": steps, "missing": [], **extra})

    def fake(api_key, model, prompt, schema):
        seen.update(model=model, prompt=prompt, schema=schema)
        return answer([
            {"utility": "U2", "player": 1, "timing": "0 秒", "reason": "擋住視線"},
            {"utility": "U9", "player": 2, "timing": "", "reason": "編造的道具"},
            {"utility": "U2", "player": 3, "timing": "", "reason": "重複"},
            {"utility": "U1", "player": 9, "timing": "", "reason": "玩家編號錯誤"},
        ], missing=[{"type": "flash", "position": "A Main", "reason": "x"},
                    {"type": "laser", "position": "?", "reason": "不存在的種類"}])

    plan = coach.ask("快攻 A", "T", utils, "k", call=fake)
    # 只給 AI 同陣營的道具；編造、重複的會被擋下
    assert "守方煙" not in seen["prompt"]
    assert seen["schema"]["properties"]["steps"]["items"]["properties"]["utility"]["enum"] == ["U1", "U2"]
    assert [s["utility"]["id"] for s in plan["steps"]] == ["c", "a"]
    assert plan["dropped"] == 2 and plan["steps"][1]["player"] is None
    assert [m["type"] for m in plan["missing"]] == ["flash"]
    assert "煙二" in coach.tactic_description(plan)

    class ApiError(Exception):
        def __init__(self, code, msg=""):
            super().__init__(msg)
            self.status_code = code

    def failing(codes):
        left = list(codes)

        def call(api_key, model, prompt, schema):
            seen["model"] = model
            if left:
                raise ApiError(*left.pop(0))
            return answer([])
        return call

    # 額度用完會換下一個模型；全部失敗時給中文說明
    assert coach.ask("q", "T", utils, "k", call=failing([(429,)]))["model"] == coach.MODELS[1]

    def message(*args, **kw):
        try:
            coach.ask(*args, **kw)
        except coach.CoachError as e:
            return str(e)
        raise AssertionError("應該要失敗")

    assert "額度" in message("q", "T", utils, "k", call=failing([(429,), (429,)]))
    assert "金鑰無效" in message("q", "T", utils, "k", call=failing([(400, "API key not valid")]))
    assert "網路" in message("q", "T", utils, "k", call=failing([(None,)]))
    assert "格式" in message("q", "T", utils, "k", call=lambda *a: "不是 JSON")
    assert "格式" in message("q", "T", utils, "k", call=lambda *a: None)
    assert "輸入問題" in message(" ", "T", utils, "k")
    assert "金鑰" in message("q", "T", utils, "")
    assert "CT" in message("q", "CT", [utils[0]], "k")


if __name__ == "__main__":
    test_coach()
    test_images()
    test_gamelog()
    test_getpos()
    test_db()
    test_radar()
    print("all tests passed")
