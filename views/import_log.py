"""從 CS2 的 console.log 匯入 getpos：在遊戲裡連續按鍵記錄，回到網頁再一次整理。"""
from datetime import date
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from core import db, gamelog, radar
from core.config import (AREAS, MAP_KEY, MAP_NAME, SIDE_COLORS, SIDES, THROW_TYPES,
                         UTILITY_TYPES)
from core.getpos import coords
from core.images import save_upload

st.title("📥 從遊戲紀錄匯入")

ss = st.session_state
ss.setdefault("imp_v", 0)   # 每次儲存／略過後換新，讓下拉選單回到下一組預設值

settings = gamelog.load_settings()
log_path = settings.get("console_log") or str(gamelog.find_console_log() or "")

with st.expander("第一次使用：設定步驟", expanded=not log_path or not Path(log_path).exists()):
    st.markdown(
        """
**1. 讓遊戲把控制台內容存成檔案**
Steam 收藏庫 → 對 Counter-Strike 2 按右鍵 → 內容 → 一般 → 啟動選項，加上：
```
-condebug
```
之後開遊戲，控制台內容就會寫到 `game/csgo/console.log`。

**2. 綁定記錄按鍵**（只要設定一次）
進到自己開的練習地圖，控制台輸入：
```
sv_cheats 1
bind "p" "getpos"
```

**3. 在遊戲裡連續錄**
每個道具：站好、準星對準 → 按 **P**（投擲點）→ 丟出去 → 走到落點 → 按 **P**（落點）。
可以一次錄很多個，按錯了也沒關係，下面可以略過。
建議同時按 **F12** 用 Steam 截圖，之後在表單上傳。

**4. 回到這頁**，按「重新讀取」，把每兩筆紀錄配成一個道具。

> 提醒：重新開遊戲時 console.log 可能會被清空，建議每次錄完就來匯入。
"""
    )

# ---------- console.log 路徑 ----------
c1, c2 = st.columns([5, 1], vertical_alignment="bottom")
new_path = c1.text_input("console.log 位置", value=log_path,
                         help="程式會自動從 Steam 遊戲庫找 CS2 的安裝位置")
if new_path != settings.get("console_log"):
    settings["console_log"] = new_path
    gamelog.save_settings(settings)
c2.button("🔄 重新讀取", width="stretch")

captures, error = gamelog.read_captures(new_path) if new_path else ([], "請填入 console.log 位置")
if error:
    st.warning(error + "\n\n還沒設定 `-condebug` 的話，請先看上方的設定步驟。")
    st.stop()

utils = db.all_utilities(MAP_NAME)
gamelog.mark_status(captures, utils, settings.get("ignored"))
new = [c for c in captures if c["status"] == "new"]

m1, m2, m3 = st.columns(3)
m1.metric("紀錄中的 getpos", len(captures))
m2.metric("待整理", len(new))
m3.metric("已匯入的道具", sum(1 for u in utils if u.get("land_setpos")))

STATUS = {"new": "🆕 待整理", "throw": "✅ 投擲點", "land": "✅ 落點", "ignored": "⏭️ 已略過"}
with st.expander(f"全部紀錄（{len(captures)}）"):
    st.dataframe(
        [{"#": c["n"], "狀態": STATUS[c["status"]], "座標 setpos": c["setpos"],
          "角度 setang": c["setang"], "log 行號": c["line"]} for c in captures],
        hide_index=True, width="stretch")

if not new:
    st.success("所有紀錄都整理完了。回遊戲錄更多道具，再按「重新讀取」。")
    st.stop()

# ---------- 選擇一組投擲點＋落點 ----------
st.subheader("整理一筆道具")
by_n = {c["n"]: c for c in new}
label = lambda n: f"#{n}　{by_n[n]['setpos']}" if n else "（沒有落點）"

s1, s2 = st.columns(2)
throw_n = s1.selectbox("投擲點", list(by_n), index=0, format_func=label,
                       key=f"imp_throw_{ss.imp_v}")
land_options = [n for n in by_n if n != throw_n] + [None]
land_n = s2.selectbox("落點", land_options, index=0, format_func=label,
                      key=f"imp_land_{ss.imp_v}")
throw, land = by_n[throw_n], by_n.get(land_n)

b1, b2, _ = st.columns([1, 1, 2])
if b1.button(f"⏭️ 略過 #{throw_n}（按錯的）", width="stretch"):
    settings.setdefault("ignored", []).append(throw["key"])
    gamelog.save_settings(settings)
    ss.imp_v += 1
    st.rerun()
if land and b2.button(f"⏭️ 略過 #{land_n}", width="stretch"):
    settings.setdefault("ignored", []).append(land["key"])
    gamelog.save_settings(settings)
    ss.imp_v += 1
    st.rerun()

# ---------- 雷達預覽：確認是哪一個道具 ----------
cfg = radar.load_radar()
image = radar.radar_image(cfg)
placed, _, _ = radar.place(utils, cfg, radar.radar_size(image))
marks = []
tx, ty = radar.world_to_radar(*coords(throw["setpos"])[:2], cfg)
marks.append({"x": tx, "y": ty, "label": f"投擲點 #{throw_n}", "color": "#f59e0b"})
if land:
    lx, ly = radar.world_to_radar(*coords(land["setpos"])[:2], cfg)
    marks.append({"x": lx, "y": ly, "label": f"落點 #{land_n}", "color": "#2dd4bf"})

form_col, map_col = st.columns([1, 1], gap="medium")
with map_col:
    fig = radar.build_figure(cfg, image, radar.cluster_landings(placed), height=520, marks=marks)
    if land:
        fig.add_trace(go.Scatter(x=[tx, lx], y=[ty, ly], mode="lines", hoverinfo="skip",
                                 line=dict(color="#f9fafb", width=2, dash="dot"),
                                 showlegend=False))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "scrollZoom": True})
    st.caption("✕ 是這兩筆紀錄的位置，圓點是已經建立的道具。用位置回想這是哪一個道具。")

# ---------- 填寫資料 ----------
with form_col:
    with st.form(f"imp_form_{ss.imp_v}"):
        c1, c2, c3 = st.columns(3)
        side = c1.selectbox("攻守方", list(SIDES), format_func=SIDES.get)
        area = c2.selectbox("區域", AREAS)
        utype = c3.selectbox("種類", list(UTILITY_TYPES), format_func=UTILITY_TYPES.get)
        name = st.text_input("道具名稱 *", placeholder="例如：Highway 煙")
        target = st.text_input("落點名稱", placeholder="例如：Highway")
        start_desc = st.text_area("投擲起點描述 *", height=68)
        aim_desc = st.text_area("瞄準位置描述 *", height=68)
        throw_type = st.selectbox("投擲方式", THROW_TYPES)
        i1, i2, i3 = st.columns(3)
        img_start = i1.file_uploader("起點截圖", type=["png", "jpg", "jpeg", "webp"])
        img_aim = i2.file_uploader("瞄準截圖", type=["png", "jpg", "jpeg", "webp"])
        img_land = i3.file_uploader("落點截圖", type=["png", "jpg", "jpeg", "webp"])
        source = st.text_input("資料來源", value="自行實測")
        video_url = st.text_input("教學影片網址（選填）")
        verified = st.checkbox("已在遊戲中實測（落點正確）", value=True)
        notes = st.text_area("備註（選填）", height=68)
        submitted = st.form_submit_button("儲存並整理下一筆", type="primary", width="stretch")

    if submitted:
        if not name.strip() or not start_desc.strip() or not aim_desc.strip():
            st.error("請填寫道具名稱、投擲起點描述、瞄準位置描述")
        else:
            uid = db.next_utility_id(MAP_KEY, side, utype)
            db.add_utility({
                "id": uid, "map": MAP_NAME, "side": side, "area": area, "type": utype,
                "name": name.strip(), "target": target.strip() or None,
                "start_desc": start_desc.strip(), "aim_desc": aim_desc.strip(),
                "throw_type": throw_type,
                "setpos": throw["setpos"], "setang": throw["setang"],
                "land_setpos": land["setpos"] if land else None,
                "img_start": save_upload(img_start, uid, "start"),
                "img_aim": save_upload(img_aim, uid, "aim"),
                "img_land": save_upload(img_land, uid, "land"),
                "video_url": video_url.strip() or None, "source": source.strip() or None,
                "verified": verified,
                "verified_date": date.today().isoformat() if verified else None,
                "notes": notes.strip() or None,
            })
            st.toast(f"已儲存：{name.strip()}")
            ss.imp_v += 1
            st.rerun()
