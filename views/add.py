from datetime import date

import streamlit as st

from core import db
from core.config import AREAS, MAP_KEY, MAP_NAME, SIDES, THROW_TYPES, UTILITY_TYPES
from core.getpos import parse_getpos, parse_setpos
from core.images import save_upload as _save_image

st.title(f"➕ 新增 {MAP_NAME} 道具")

with st.expander("實測流程（第一次使用請看）"):
    st.markdown(
        """
1. 在 CS2 開啟練習地圖，控制台輸入：
   ```
   sv_cheats 1
   sv_infinite_ammo 1
   sv_grenade_trajectory_prac_pipreview 1
   ```
2. 站到投擲位置、準星對準瞄準點，輸入 `getpos`。
3. 把控制台輸出的整行 `setpos ...;setang ...` 貼到下方「投擲點 getpos」欄位。
4. 實際投一次，走到道具落地的位置再打一次 `getpos`，貼到「落點 getpos」欄位，雷達上才會出現這個落點。
5. 截三張圖：站位、準星、道具落地效果。
6. 確認落點正確後，勾選「已在遊戲中實測」。
"""
    )


st.info("想在遊戲裡連續錄多個道具、不用每次切出來貼上？試試「從遊戲紀錄匯入」頁。")

with st.form("add_utility", clear_on_submit=True):
    c1, c2, c3 = st.columns(3)
    side = c1.selectbox("攻守方", list(SIDES), format_func=SIDES.get)
    area = c2.selectbox("區域", AREAS)
    utype = c3.selectbox("道具種類", list(UTILITY_TYPES), format_func=UTILITY_TYPES.get)

    name = st.text_input("道具名稱 *", placeholder="例如：Highway 煙")
    target = st.text_input("落點（煙／閃要落在哪裡）")
    start_desc = st.text_area("投擲起點描述 *", height=70)
    aim_desc = st.text_area("瞄準位置描述 *", height=70)
    throw_type = st.selectbox("投擲方式", THROW_TYPES)
    getpos_raw = st.text_input("投擲點 getpos 輸出（站好、瞄準後打 getpos）",
                               placeholder="setpos -1234.56 567.89 -100.00;setang -12.30 45.60 0.00")
    land_raw = st.text_input("落點 getpos 輸出（走到道具落地的位置再打一次 getpos）",
                             placeholder="setpos 456.78 -890.12 0.00;setang 0.00 0.00 0.00")

    st.markdown("**截圖**")
    i1, i2, i3 = st.columns(3)
    img_start = i1.file_uploader("起點", type=["png", "jpg", "jpeg", "webp"])
    img_aim = i2.file_uploader("瞄準", type=["png", "jpg", "jpeg", "webp"])
    img_land = i3.file_uploader("落點", type=["png", "jpg", "jpeg", "webp"])

    video_url = st.text_input("教學影片網址（選填）")
    source = st.text_input("資料來源", placeholder="參考教學的網址，或寫「自行實測」")
    v1, v2 = st.columns(2)
    verified = v1.checkbox("已在遊戲中實測")
    verified_date = v2.date_input("實測日期", value=date.today())
    notes = st.text_area("備註（選填）", height=70)

    submitted = st.form_submit_button("儲存", type="primary")

if submitted:
    errors = []
    if not name.strip():
        errors.append("請填寫道具名稱")
    if not start_desc.strip() or not aim_desc.strip():
        errors.append("請填寫投擲起點與瞄準位置描述")
    setpos, setang = parse_getpos(getpos_raw)
    if getpos_raw.strip() and setpos is None:
        errors.append("投擲點 getpos 無法解析，請貼上完整的 setpos ...;setang ... 一行")
    land_setpos = parse_setpos(land_raw)
    if land_raw.strip() and land_setpos is None:
        errors.append("落點 getpos 無法解析，請貼上包含 setpos ... 的那一行")

    if errors:
        for e in errors:
            st.error(e)
        st.warning("表單已清空，請重新填寫。")
    else:
        uid = db.next_utility_id(MAP_KEY, side, utype)
        item = {
            "id": uid, "map": MAP_NAME, "side": side, "area": area, "type": utype,
            "name": name.strip(), "target": target.strip() or None,
            "start_desc": start_desc.strip(), "aim_desc": aim_desc.strip(),
            "throw_type": throw_type, "setpos": setpos, "setang": setang,
            "img_start": _save_image(img_start, uid, "start"),
            "img_aim": _save_image(img_aim, uid, "aim"),
            "img_land": _save_image(img_land, uid, "land"),
            "video_url": video_url.strip() or None, "source": source.strip() or None,
            "verified": verified,
            "verified_date": verified_date.isoformat() if verified else None,
            "notes": notes.strip() or None,
            "land_setpos": land_setpos,
        }
        db.add_utility(item)
        st.success(f"已儲存：{item['name']}（id：{uid}）")
        if setpos:
            st.caption(f"座標 setpos {setpos}　角度 setang {setang}")
