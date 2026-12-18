"""編輯／刪除道具的對話框。"""
from datetime import date

import streamlit as st

from . import db
from .config import AREAS, ROOT, SIDES, THROW_TYPES, UTILITY_TYPES
from .getpos import parse_getpos, parse_setpos, teleport_command
from .images import delete_file, save_upload

IMAGE_FIELDS = (("img_start", "start", "起點截圖"),
                ("img_aim", "aim", "瞄準截圖"),
                ("img_land", "land", "落點截圖"))


def _index(options, value):
    return options.index(value) if value in options else 0


@st.dialog("✏️ 編輯道具", width="large")
def edit_dialog(u):
    k = f"edit-{u['id']}"
    c1, c2, c3 = st.columns(3)
    side = c1.selectbox("攻守方", list(SIDES), index=_index(list(SIDES), u["side"]),
                        format_func=SIDES.get, key=f"{k}-side")
    area = c2.selectbox("區域", AREAS, index=_index(AREAS, u["area"]), key=f"{k}-area")
    utype = c3.selectbox("種類", list(UTILITY_TYPES), index=_index(list(UTILITY_TYPES), u["type"]),
                         format_func=UTILITY_TYPES.get, key=f"{k}-type")
    name = st.text_input("道具名稱 *", value=u["name"], key=f"{k}-name")
    target = st.text_input("落點名稱", value=u.get("target") or "", key=f"{k}-target")
    start_desc = st.text_area("投擲起點描述 *", value=u.get("start_desc") or "", height=68,
                              key=f"{k}-start")
    aim_desc = st.text_area("瞄準位置描述 *", value=u.get("aim_desc") or "", height=68,
                            key=f"{k}-aim")
    throw_type = st.selectbox("投擲方式", THROW_TYPES, index=_index(THROW_TYPES, u.get("throw_type")),
                              key=f"{k}-throw")
    throw_raw = st.text_input("投擲點 getpos", key=f"{k}-tpos",
                              value=teleport_command(u.get("setpos"), u.get("setang")) or "")
    land_raw = st.text_input("落點 getpos", key=f"{k}-lpos",
                             value=f"setpos {u['land_setpos']}" if u.get("land_setpos") else "")

    st.markdown("**截圖**（上傳新檔會取代舊的）")
    img_cols = st.columns(3)
    uploads, removes = {}, {}
    for col, (field, kind, label) in zip(img_cols, IMAGE_FIELDS):
        with col:
            if u.get(field):
                if (ROOT / u[field]).exists():
                    st.image(str(ROOT / u[field]), width="stretch")
                removes[field] = st.checkbox("刪除這張", key=f"{k}-rm-{field}")
            uploads[field] = st.file_uploader(label, type=["png", "jpg", "jpeg", "webp"],
                                              key=f"{k}-up-{field}")

    video_url = st.text_input("教學影片網址", value=u.get("video_url") or "", key=f"{k}-video")
    source = st.text_input("資料來源", value=u.get("source") or "", key=f"{k}-source")
    v1, v2 = st.columns(2)
    verified = v1.checkbox("已在遊戲中實測", value=bool(u["verified"]), key=f"{k}-ver")
    old_date = u.get("verified_date")
    verified_date = v2.date_input("實測日期", key=f"{k}-vdate",
                                  value=date.fromisoformat(old_date) if old_date else date.today())
    notes = st.text_area("備註", value=u.get("notes") or "", height=68, key=f"{k}-notes")

    s1, s2 = st.columns(2)
    if s2.button("取消", width="stretch", key=f"{k}-cancel"):
        st.rerun()
    if not s1.button("儲存修改", type="primary", width="stretch", key=f"{k}-save"):
        return

    errors = []
    if not name.strip() or not start_desc.strip() or not aim_desc.strip():
        errors.append("請填寫道具名稱、投擲起點描述、瞄準位置描述")
    setpos, setang = parse_getpos(throw_raw)
    if throw_raw.strip() and setpos is None:
        errors.append("投擲點 getpos 無法解析，請貼上完整的 setpos ...;setang ... 一行")
    land_setpos = parse_setpos(land_raw)
    if land_raw.strip() and land_setpos is None:
        errors.append("落點 getpos 無法解析，請貼上包含 setpos ... 的那一行")
    if errors:
        for e in errors:
            st.error(e)
        return

    item = dict(u)
    item.update(
        side=side, area=area, type=utype, name=name.strip(), target=target.strip() or None,
        start_desc=start_desc.strip(), aim_desc=aim_desc.strip(), throw_type=throw_type,
        setpos=setpos, setang=setang, land_setpos=land_setpos,
        video_url=video_url.strip() or None, source=source.strip() or None,
        verified=verified, verified_date=verified_date.isoformat() if verified else None,
        notes=notes.strip() or None,
    )
    for field, kind, _ in IMAGE_FIELDS:
        old = u.get(field)
        if uploads[field] is not None:
            new = save_upload(uploads[field], u["id"], kind)
            if old and old != new:
                delete_file(old)
            item[field] = new
        elif removes.get(field):
            delete_file(old)
            item[field] = None
    item.pop("position", None)
    db.update_utility(item)
    st.toast(f"已更新：{item['name']}")
    st.rerun()


@st.dialog("🗑️ 刪除道具")
def delete_dialog(u):
    st.markdown(f"確定要刪除 **{u['name']}** 嗎？")
    st.caption("收藏和戰術組合裡的這個道具會一併移除，截圖檔案也會刪除。刪除後無法復原。")
    c1, c2 = st.columns(2)
    if c1.button("確定刪除", type="primary", width="stretch", key=f"del-ok-{u['id']}"):
        removed = db.delete_utility(u["id"])
        for field, _, _ in IMAGE_FIELDS:
            delete_file((removed or {}).get(field))
        st.toast(f"已刪除：{u['name']}")
        st.rerun()
    if c2.button("取消", width="stretch", key=f"del-cancel-{u['id']}"):
        st.rerun()
