"""雷達查詢頁：雷達上顯示落點 → 點落點看投擲起點 → 點起點看教學。"""
import streamlit as st

from core import db, radar
from core.config import MAP_NAME, SIDES, UTILITY_TYPES
from core.ui import TYPE_ICON, utility_card

ss = st.session_state
ss.setdefault("sel_land", None)   # 被點選的落點 key
ss.setdefault("sel_util", None)   # 被點選的道具 id
ss.setdefault("radar_v", 0)       # 雷達圖元件版本：每處理一次點擊就換新，清掉殘留的選取狀態


def select(land=None, util=None):
    ss.sel_land, ss.sel_util = land, util
    ss.radar_v += 1


# ---------- 側邊欄篩選 ----------
with st.sidebar:
    side = st.segmented_control("陣營", ["全部", "T", "CT"], default="全部",
                                key="f_side") or "全部"
    base = db.search_utilities(MAP_NAME, sides=None if side == "全部" else [side])
    counts = {t: sum(1 for u in base if u["type"] == t) for t in UTILITY_TYPES}
    types = st.pills(
        "道具種類（不選＝全部）", list(UTILITY_TYPES), selection_mode="multi",
        format_func=lambda t: f"{TYPE_ICON[t]} {UTILITY_TYPES[t].split()[0]} {counts[t]}",
        key="f_types")
    keyword = st.text_input("搜尋", placeholder="名稱、落點、描述…", key="f_kw")
    verified_only = st.toggle("只看已實測", key="f_ver")
    fav_only = st.toggle("只看收藏", key="f_fav")

favorites = db.favorite_ids()
utils = db.search_utilities(MAP_NAME, sides=None if side == "全部" else [side],
                            types=types or None, keyword=keyword,
                            verified_only=verified_only)
if fav_only:
    utils = [u for u in utils if u["id"] in favorites]

cfg = radar.load_radar()
image = radar.radar_image(cfg)
placed, missing, outside = radar.place(utils, cfg, radar.radar_size(image))
clusters = radar.cluster_landings(placed)
by_key = {c["key"]: c for c in clusters}
by_id = {u["id"]: u for u in utils}

# ---------- 處理雷達上的點擊（在畫圖之前，才能馬上反映） ----------
event = ss.get(f"radar-{ss.radar_v}")
points =(event or {}).get("selection", {}).get("points", []) if event else []
for p in points:
    cd = p.get("customdata")
    if isinstance(cd, list):
        cd = cd[0] if cd else None
    if not isinstance(cd, str):
        continue
    if cd.startswith("L|"):
        select(land=cd)
    elif cd.startswith("U|"):
        select(land=ss.sel_land, util=cd[2:])
    break

# 篩選改變後，選取的東西可能已經不在畫面上
if ss.sel_land and ss.sel_land not in by_key:
    ss.sel_land = None
if ss.sel_util and ss.sel_util not in by_id:
    ss.sel_util = None
selected = by_key.get(ss.sel_land)

# ---------- 版面 ----------
st.markdown(f"## {MAP_NAME}")
map_col, side_col = st.columns([2, 1], gap="medium")

with map_col:
    fig = radar.build_figure(cfg, image, clusters, selected, ss.sel_util)
    st.plotly_chart(fig, key=f"radar-{ss.radar_v}", on_select="rerun",
                    selection_mode="points", width="stretch",
                    config={"displayModeBar": False, "scrollZoom": True})
    legend = "　".join(f"<span style='color:{c}'>●</span> {UTILITY_TYPES[t].split()[0]}"
                      for t, c in radar.TYPE_COLORS.items())
    st.markdown(f"<small>{legend}　｜　起點："
                f"<span style='color:{radar.SIDE_COLORS['T']}'>●</span> T　"
                f"<span style='color:{radar.SIDE_COLORS['CT']}'>●</span> CT　｜　滾輪縮放、拖曳移動</small>",
                unsafe_allow_html=True)
    if not cfg.get("confirmed"):
        st.caption("⚠️ 雷達換算參數尚未確認，落點位置可能有偏差，請到「雷達設定」頁校正。")
    if outside:
        st.warning(f"{len(outside)} 筆道具的落點超出雷達範圍，通常是換算參數不正確。")

with side_col:
    if ss.sel_util and ss.sel_util in by_id:
        u = by_id[ss.sel_util]
        if st.button("← 返回", key="back-util"):
            select(land=ss.sel_land)
            st.rerun()
        utility_card(u, "radar", favorites=favorites, tactics=db.list_tactics(MAP_NAME),
                     compact=True, manage=True)

    elif selected:
        if st.button("← 返回全部落點", key="back-land"):
            select()
            st.rerun()
        st.markdown(f"### {TYPE_ICON[selected['type']]} {selected['label']}")
        st.caption(f"{len(selected['items'])} 種丟法　·　點雷達上的起點，或下方清單查看教學")
        for it in selected["items"]:
            star = "★ " if it["id"] in favorites else ""
            badge = "✅" if it["verified"] else "⚠️"
            label = f"{star}{it['name']}　[{it['side']}] {it.get('throw_type') or ''} {badge}"
            if st.button(label, key=f"pick-{it['id']}", width="stretch"):
                select(land=selected["key"], util=it["id"])
                st.rerun()

    else:
        st.markdown("### 選擇落點")
        st.caption("點雷達上的圓點，查看可以丟到那裡的所有投擲方式。")
        c1, c2, c3 = st.columns(3)
        c1.metric("顯示中的道具", len(utils))
        c2.metric("落點", len(clusters))
        c3.metric("已實測", sum(1 for u in utils if u["verified"]))
        if not utils:
            st.info("沒有符合條件的道具。資料庫是空的話，請到「新增道具」頁輸入。")

    if missing:
        with st.expander(f"尚未標示落點座標的道具（{len(missing)}）"):
            st.caption("這些道具沒有填「落點 getpos」，所以無法標在雷達上。")
            for it in missing:
                if st.button(f"{TYPE_ICON[it['type']]} {it['name']}", key=f"miss-{it['id']}",
                             width="stretch"):
                    select(util=it["id"])
                    st.rerun()
