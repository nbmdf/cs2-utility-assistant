"""雷達設定：雷達底圖、點擊式兩點校正、手動參數、驗證。"""
from pathlib import Path

import streamlit as st
from PIL import ImageDraw
from streamlit_image_coordinates import streamlit_image_coordinates

from core import db, radar
from core.config import MAP_KEY, MAP_NAME, RADAR_DIR, ROOT
from core.getpos import coords, parse_setpos

st.title(f"🧭 {MAP_NAME} 雷達設定")

ss = st.session_state
ss.setdefault("cal_p1", None)       # 點 1 在雷達圖上的像素 (x, y)
ss.setdefault("cal_p2", None)
ss.setdefault("cal_target", "點 1")
ss.setdefault("cal_last", None)     # 上一次處理過的點擊，避免重複套用

cfg = radar.load_radar()
image = radar.radar_image(cfg)

# ---------- 1. 雷達底圖 ----------
st.subheader("1. 雷達底圖")
if image is not None:
    st.success(f"目前使用：{cfg['image']}（{image.width}×{image.height}）")
with st.expander("更換雷達圖", expanded=image is None):
    st.caption("換了雷達圖之後，換算參數一定要重新校正。")
    upload = st.file_uploader("上傳雷達圖（PNG / JPG）", type=["png", "jpg", "jpeg", "webp"])
    if upload is not None and st.button("使用這張雷達圖", type="primary"):
        RADAR_DIR.mkdir(parents=True, exist_ok=True)
        path = RADAR_DIR / f"{MAP_KEY}_radar{Path(upload.name).suffix.lower()}"
        path.write_bytes(upload.getbuffer())
        cfg.update(image=path.relative_to(ROOT).as_posix(), confirmed=False)
        radar.save_radar(cfg)
        ss.cal_p1 = ss.cal_p2 = None
        st.rerun()

if image is None:
    st.stop()

# ---------- 2. 兩點校正 ----------
st.subheader("2. 兩點校正")
st.markdown(
    "讓程式知道「遊戲座標」對應到「這張圖的哪個像素」。\n"
    "1. 在遊戲裡站到一個好認的位置，控制台打 `getpos`，貼到下方「點 1」。\n"
    "2. 在地圖上**點一下同一個位置**。\n"
    "3. 換一個**離很遠、而且上下左右都錯開**的位置，重複一次當作「點 2」。\n\n"
    "建議：點 1 選 A 點的 Default Box（格子 E5），點 2 選 Sun Room／Toxic 附近（格子 I14）或 T Spawn 角落。")

W, H = image.size
left, right = st.columns([3, 2], gap="medium")

with right:
    ss.cal_target = st.radio("地圖上點一下會設定：", ["點 1", "點 2"], horizontal=True,
                             index=0 if ss.cal_target == "點 1" else 1)
    g1 = st.text_input("點 1 的 getpos", key="cal_g1",
                       placeholder="setpos ... ;setang ...")
    st.caption(f"點 1 像素：{tuple(round(v) for v in ss.cal_p1) if ss.cal_p1 else '尚未點選'}")
    g2 = st.text_input("點 2 的 getpos", key="cal_g2",
                       placeholder="setpos ... ;setang ...")
    st.caption(f"點 2 像素：{tuple(round(v) for v in ss.cal_p2) if ss.cal_p2 else '尚未點選'}")

    if st.button("計算並套用", type="primary", width="stretch"):
        c1, c2 = coords(parse_setpos(g1)), coords(parse_setpos(g2))
        if not c1 or not c2:
            st.error("兩個 getpos 都要貼上（包含 setpos 的那一行）")
        elif not ss.cal_p1 or not ss.cal_p2:
            st.error("兩個點都要在地圖上點選位置")
        else:
            try:
                result = radar.calibrate(c1[:2], ss.cal_p1, c2[:2], ss.cal_p2)
            except ValueError as e:
                st.error(str(e))
            else:
                cfg.update(result, confirmed=False)
                radar.save_radar(cfg)
                st.success(f"已套用：pos_x={result['pos_x']}、pos_y={result['pos_y']}、"
                           f"scale={result['scale']}。到下方「4. 驗證」確認後再勾選「已確認」。")
    if st.button("清除點選", width="stretch"):
        ss.cal_p1 = ss.cal_p2 = ss.cal_last = None
        st.rerun()

with left:
    # 在圖上畫出已點選的兩個點
    shown = image.convert("RGB").copy()
    draw = ImageDraw.Draw(shown)
    r = max(6, W // 120)
    for label, p, color in (("1", ss.cal_p1, "#f43f5e"), ("2", ss.cal_p2, "#38bdf8")):
        if p:
            x, y = p
            draw.ellipse([x - r, y - r, x + r, y + r], outline=color, width=3)
            draw.line([x - 2 * r, y, x + 2 * r, y], fill=color, width=2)
            draw.line([x, y - 2 * r, x, y + 2 * r], fill=color, width=2)
            draw.text((x + r + 4, y - r - 12), label, fill=color)
    click = streamlit_image_coordinates(shown, key="cal_img", width="stretch",
                                        cursor="crosshair", image_format="JPEG")
    if click:
        sig = (click.get("x"), click.get("y"), click.get("unix_time"))
        if sig != ss.cal_last:
            ss.cal_last = sig
            k = W / click.get("width", W)   # 顯示大小 → 原始像素
            p = (click["x"] * k, click["y"] * k)
            if ss.cal_target == "點 1":
                ss.cal_p1 = p
                ss.cal_target = "點 2"     # 自動換到下一個點
            else:
                ss.cal_p2 = p
            st.rerun()

# ---------- 3. 手動參數 ----------
with st.expander(f"3. 目前參數：pos_x={cfg['pos_x']}、pos_y={cfg['pos_y']}、scale={cfg['scale']}"
                 + ("（已確認）" if cfg.get("confirmed") else "（未確認）")):
    with st.form("radar_params"):
        c1, c2, c3 = st.columns(3)
        pos_x = c1.number_input("pos_x", value=float(cfg["pos_x"]), format="%.2f")
        pos_y = c2.number_input("pos_y", value=float(cfg["pos_y"]), format="%.2f")
        scale = c3.number_input("scale", value=float(cfg["scale"]), min_value=0.01, format="%.4f")
        if st.form_submit_button("儲存參數"):
            cfg.update(pos_x=pos_x, pos_y=pos_y, scale=scale)
            radar.save_radar(cfg)
            st.rerun()

# ---------- 4. 驗證 ----------
st.subheader("4. 驗證")
st.caption("在遊戲裡隨便站一個位置打 getpos 貼在這裡，地圖上會出現紅色 ✕。"
           "✕ 和你實際站的位置一致，就代表校正正確。")
test_raw = st.text_input("測試用 getpos", key="verify_g")
marks = []
t = coords(parse_setpos(test_raw))
if test_raw.strip() and not t:
    st.error("無法解析，請貼上包含 setpos 的那一行")
elif t:
    vx, vy = radar.world_to_radar(t[0], t[1], cfg)
    marks.append({"x": vx, "y": vy, "label": "測試點"})
    st.caption(f"換算結果：像素 ({vx:.0f}, {vy:.0f})")

placed, missing, outside = radar.place(db.all_utilities(MAP_NAME), cfg, (W, H))
fig = radar.build_figure(cfg, image, radar.cluster_landings(placed), height=640, marks=marks)
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "scrollZoom": True})
st.caption(f"已標示 {len(placed)} 筆　·　沒有落點座標 {len(missing)} 筆　·　超出範圍 {len(outside)} 筆")

confirmed = st.checkbox("已確認校正正確（測試點和道具落點都對得上地圖）",
                        value=cfg.get("confirmed", False))
if confirmed != cfg.get("confirmed", False):
    cfg["confirmed"] = confirmed
    radar.save_radar(cfg)
    st.rerun()
