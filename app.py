"""CS2 Utility Assistant 進入點：streamlit run app.py"""
import streamlit as st

from core import db
from core.config import MAP_NAME

st.set_page_config(page_title="CS2 Utility Assistant", page_icon="💨", layout="wide")

db.ensure_ready()

with st.sidebar:
    st.markdown(f"### CS2 Utility Assistant\n地圖：**{MAP_NAME}**")

pages = st.navigation([
    st.Page("views/search.py", title="雷達查詢", icon="🎯", default=True),
    st.Page("views/favorites.py", title="我的收藏", icon="⭐"),
    st.Page("views/tactics.py", title="戰術組合", icon="🗺️"),
    st.Page("views/coach.py", title="AI 戰術教練", icon="🤖"),
    st.Page("views/import_log.py", title="從遊戲紀錄匯入", icon="📥"),
    st.Page("views/add.py", title="手動新增道具", icon="➕"),
    st.Page("views/radar_settings.py", title="雷達設定", icon="🧭"),
])
pages.run()
