"""AI 戰術教練頁：輸入情境 → AI 從道具庫排戰術 → 雷達預覽 → 存成戰術組合。"""
from datetime import date

import streamlit as st

from core import coach, db, radar
from core.config import AREAS, MAP_NAME, SIDES, UTILITY_TYPES
from core.ui import TYPE_ICON, utility_card

DAILY_LIMIT = 50      # 共用金鑰時，整個網站每天最多問幾次，避免額度被別人用完

ss = st.session_state
ss.setdefault("coach_plan", None)
ss.setdefault("coach_saved", False)
ss.setdefault("coach_key", "")      # 使用者自己貼的金鑰；存在這裡，切換頁面才不會不見

st.title("🤖 AI 戰術教練")
st.caption("描述你想打的戰術，AI 會從你的道具庫挑選道具、排出順序。只會用你已經建立的道具。")


@st.cache_resource
def usage():
    return {"day": None, "count": 0}


def shared_key():
    """環境變數或 .streamlit/secrets.toml 裡的金鑰。"""
    key = coach.env_api_key()
    if key:
        return key
    try:
        return st.secrets.get("GEMINI_API_KEY")
    except FileNotFoundError:      # 沒有 secrets.toml
        return None


# ---------- API 金鑰 ----------
key = shared_key()
is_shared = bool(key)
if not key:
    with st.expander("🔑 設定 API 金鑰", expanded=not ss.coach_plan):
        st.markdown(
            "使用 AI 需要一組 Google Gemini 的 API 金鑰，有免費額度。\n"
            "1. 打開 [Google AI Studio](https://aistudio.google.com/apikey)，登入 Google 帳號。\n"
            "2. 按 **Create API key**（建立 API 金鑰），複製產生的金鑰。\n"
            "3. 貼到下面。金鑰只保留在這次連線，重新整理網頁就會清除。")
        ss.setdefault("coach_key_input", ss.coach_key)
        ss.coach_key = st.text_input("API 金鑰", type="password", key="coach_key_input").strip()
    key = ss.coach_key

# ---------- 提問 ----------
utils = db.all_utilities(MAP_NAME)
with st.form("coach_form"):
    c1, c2 = st.columns(2)
    side = c1.radio("陣營", list(SIDES), format_func=SIDES.get, horizontal=True)
    area = c2.selectbox("目標區域", [None, *AREAS], format_func=lambda a: a or "由 AI 判斷")
    question = st.text_area(
        "你想怎麼打？", max_chars=coach.MAX_QUESTION, height=90,
        placeholder="例如：我們 5 個人想快攻 A 點，對方有一個狙擊手。\n或：進 A 點要封哪裡的煙？")
    submitted = st.form_submit_button("問 AI 教練", type="primary")
st.caption("免費額度的內容可能會被 Google 用來改善產品，請不要輸入個人資料。")

if submitted:
    u = usage()
    if u["day"] != date.today():
        u.update(day=date.today(), count=0)
    if is_shared and u["count"] >= DAILY_LIMIT:
        st.error("這個網站今天的 AI 使用次數已經用完，請明天再來。")
    else:
        try:
            with st.spinner("AI 教練思考中，大約需要 10～30 秒…"):
                ss.coach_plan = coach.ask(question, side, utils, key, area=area)
                ss.coach_saved = False
            if is_shared:
                u["count"] += 1
        except coach.CoachError as e:
            ss.coach_plan = None
            st.error(str(e))

# ---------- 顯示結果 ----------
plan = ss.coach_plan
if not plan:
    st.stop()

# 產生戰術之後，道具可能被編輯或刪除，重新讀一次
steps = [{**s, "utility": u} for s in plan["steps"] if (u := db.get_utility(s["utility"]["id"]))]
is_tactic = plan["kind"] == "tactic"

st.divider()
st.subheader(plan["title"])
st.caption(f"{SIDES[plan['side']]}　·　{plan['area'] or ''}　·　模型：{plan['model']}")
st.markdown(plan["answer"])
if plan["dropped"]:
    st.caption(f"AI 有 {plan['dropped']} 個道具不存在或重複，已自動移除。")

if steps:
    list_col, map_col = st.columns([1, 1], gap="medium")
    with list_col:
        for n, s in enumerate(steps, start=1):
            u = s["utility"]
            with st.container(border=True):
                st.markdown(f"**{n}. {TYPE_ICON[u['type']]} {u['name']}**")
                info = [f"玩家 {s['player']}" if s["player"] else "", s["timing"],
                        u.get("throw_type") or ""]
                st.caption("　·　".join(i for i in info if i))
                st.markdown(s["reason"])
    with map_col:
        cfg = radar.load_radar()
        image = radar.radar_image(cfg)
        st.plotly_chart(radar.build_plan_figure(cfg, image, [s["utility"] for s in steps]),
                        width="stretch", key="coach_map",
                        config={"displayModeBar": False, "scrollZoom": True})
        st.caption("數字是投擲順序，虛線從投擲起點連到落點。")

if plan["missing"]:
    st.warning("**道具庫還缺這些道具**\n" + "\n".join(
        f"- {TYPE_ICON[m['type']]} {UTILITY_TYPES[m['type']].split()[0]}：{m['position']}（{m['reason']}）"
        for m in plan["missing"]))

if steps and is_tactic:
    if ss.coach_saved:
        st.success("已存到「戰術組合」，可以到那一頁調整順序。")
    elif st.button("💾 存成戰術組合", type="primary"):
        tid = db.create_tactic(plan["title"], MAP_NAME, plan["side"], plan["area"],
                               coach.tactic_description({**plan, "steps": steps}))
        for s in steps:
            db.add_to_tactic(tid, s["utility"]["id"])
        ss.coach_saved = True
        st.rerun()

if steps:
    with st.expander("查看每個道具的完整教學"):
        for s in steps:
            utility_card(s["utility"], "coach")
