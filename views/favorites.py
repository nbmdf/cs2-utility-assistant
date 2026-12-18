import streamlit as st

from core import db
from core.config import MAP_NAME
from core.ui import utility_card

st.title("⭐ 我的收藏")

items = db.list_favorites()
if not items:
    st.info("還沒有收藏的道具。到「雷達查詢」頁點選道具後按 ☆ 收藏即可加入。")

favorites = {u["id"] for u in items}
tactics = db.list_tactics(MAP_NAME)
for u in items:
    utility_card(u, "fav", favorites=favorites, tactics=tactics, manage=True)
