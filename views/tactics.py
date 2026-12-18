import streamlit as st

from core import db
from core.config import AREAS, MAP_NAME, SIDES, UTILITY_TYPES
from core.ui import utility_card

st.title(f"🗺️ {MAP_NAME} 戰術組合")
st.caption("把多個道具依投擲順序組成一套進攻或防守戰術，例如「A 點爆彈：先煙再閃」。")

with st.expander("建立新戰術", expanded=not db.list_tactics(MAP_NAME)):
    with st.form("new_tactic", clear_on_submit=True):
        name = st.text_input("戰術名稱 *", placeholder="例如：A 點快攻")
        c1, c2 = st.columns(2)
        side = c1.selectbox("攻守方", list(SIDES), format_func=SIDES.get)
        area = c2.selectbox("目標區域", AREAS)
        desc = st.text_area("說明（選填）", height=70)
        if st.form_submit_button("建立", type="primary"):
            if name.strip():
                db.create_tactic(name.strip(), MAP_NAME, side, area, desc.strip() or None)
                st.toast("已建立戰術")
                st.rerun()
            else:
                st.error("請填寫戰術名稱")

tactics = db.list_tactics(MAP_NAME)
all_utils = db.all_utilities(MAP_NAME)

for t in tactics:
    items = db.tactic_items(t["id"])
    with st.expander(f"**{t['name']}**　{SIDES[t['side']]} · {t['area'] or ''} · {len(items)} 個道具"):
        if t.get("description"):
            st.markdown(t["description"])

        # 加入道具：只列同陣營、尚未加入的道具
        in_tactic = {u["id"] for u in items}
        candidates = [u for u in all_utils if u["side"] == t["side"] and u["id"] not in in_tactic]
        if candidates:
            a1, a2 = st.columns([4, 1])
            pick = a1.selectbox(
                "加入道具", [u["id"] for u in candidates],
                format_func=lambda i: next(
                    f"{u['area']}｜{UTILITY_TYPES[u['type']]}｜{u['name']}"
                    for u in candidates if u["id"] == i),
                key=f"pick-{t['id']}", label_visibility="collapsed")
            if a2.button("加入", key=f"add-{t['id']}", width="stretch"):
                db.add_to_tactic(t["id"], pick)
                st.rerun()

        def actions(u, tid=t["id"], n=len(items)):
            b1, b2, b3 = st.columns(3)
            if b1.button("↑", key=f"up-{tid}-{u['id']}", disabled=u["position"] == 1,
                         width="stretch"):
                db.move_in_tactic(tid, u["id"], -1)
                st.rerun()
            if b2.button("↓", key=f"down-{tid}-{u['id']}", disabled=u["position"] == n,
                         width="stretch"):
                db.move_in_tactic(tid, u["id"], 1)
                st.rerun()
            if b3.button("移除", key=f"rm-{tid}-{u['id']}", width="stretch"):
                db.remove_from_tactic(tid, u["id"])
                st.rerun()

        if not items:
            st.caption("這個戰術還沒有道具。")
        for u in items:
            st.markdown(f"**步驟 {u['position']}**")
            utility_card(u, f"t{t['id']}", extra_actions=actions)

        st.divider()
        if st.button("刪除這個戰術", key=f"del-{t['id']}"):
            db.delete_tactic(t["id"])
            st.rerun()
