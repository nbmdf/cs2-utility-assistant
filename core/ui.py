"""共用的 Streamlit 元件：道具教學卡片。"""
import streamlit as st

from . import db
from .config import ROOT, SIDES, UTILITY_TYPES
from .getpos import teleport_command

TYPE_ICON = {"smoke": "💨", "flash": "⚡", "molotov": "🔥", "he": "💥"}


def _image(path, caption):
    if path and (ROOT / path).exists():
        st.image(str(ROOT / path), caption=caption, width="stretch")
    else:
        st.caption(f"（尚無{caption}截圖）")


def utility_card(u, key_prefix, favorites=None, tactics=None, extra_actions=None,
                 compact=False, manage=False):
    """顯示一筆道具。favorites/tactics 為 None 時不顯示對應按鈕。
    compact=True 時文字與截圖上下排列（給雷達旁的窄欄位用）。
    manage=True 時顯示編輯、刪除按鈕。"""
    with st.container(border=True):
        badge = "✅ 已實測" if u["verified"] else "⚠️ 未驗證"
        icon = TYPE_ICON.get(u["type"], "")
        st.markdown(f"#### {icon} {u['name']}")
        st.caption(
            f"{SIDES.get(u['side'], u['side'])}　·　{u['area']}　·　"
            f"{UTILITY_TYPES.get(u['type'], u['type'])}　·　{badge}"
            + (f"（{u['verified_date']}）" if u["verified"] and u.get("verified_date") else "")
        )

        if compact:
            media, info = st.container(), st.container()
        else:
            info, media = st.columns([1, 1])
        with info:
            if u.get("target"):
                st.markdown(f"**落點**　{u['target']}")
            st.markdown(f"**投擲起點**　{u.get('start_desc') or '—'}")
            st.markdown(f"**瞄準位置**　{u.get('aim_desc') or '—'}")
            st.markdown(f"**投擲方式**　{u.get('throw_type') or '—'}")

            links = []
            if u.get("video_url"):
                links.append(f"[教學影片]({u['video_url']})")
            if u.get("source"):
                src = u["source"]
                links.append(f"[資料來源]({src})" if src.startswith("http") else f"資料來源：{src}")
            if links:
                st.markdown("　".join(links))
            if u.get("notes"):
                st.caption(f"備註：{u['notes']}")

        with media:
            tabs = st.tabs(["起點", "瞄準", "落點"])
            for tab, field, cap in zip(tabs, ("img_start", "img_aim", "img_land"),
                                       ("起點", "瞄準", "落點")):
                with tab:
                    _image(u.get(field), cap)

        cmd = teleport_command(u.get("setpos"), u.get("setang"))
        if cmd:
            st.caption("傳送指令：先在控制台輸入 sv_cheats 1，再貼上這行（右上角可複製）")
            st.code(cmd, language=None)

        if manage:
            from .edit import delete_dialog, edit_dialog
            e1, e2 = st.columns(2)
            if e1.button("✏️ 編輯", key=f"{key_prefix}-edit-{u['id']}", width="stretch"):
                edit_dialog(u)
            if e2.button("🗑️ 刪除", key=f"{key_prefix}-del-{u['id']}", width="stretch"):
                delete_dialog(u)

        if favorites is None and tactics is None and not extra_actions:
            return

        cols = st.columns([1, 1]) if compact else st.columns([1, 1, 2])
        if favorites is not None:
            is_fav = u["id"] in favorites
            if cols[0].button("★ 取消收藏" if is_fav else "☆ 收藏",
                              key=f"{key_prefix}-fav-{u['id']}", width="stretch"):
                added = db.toggle_favorite(u["id"])
                st.toast("已加入收藏" if added else "已取消收藏")
                st.rerun()
        if tactics is not None:
            with cols[1].popover("＋ 加入戰術", width="stretch"):
                options = [t for t in tactics if t["side"] == u["side"]]
                if not options:
                    st.caption("還沒有同陣營的戰術，請先到「戰術組合」頁建立。")
                else:
                    tid = st.selectbox(
                        "選擇戰術", [t["id"] for t in options],
                        format_func=lambda i: next(t["name"] for t in options if t["id"] == i),
                        key=f"{key_prefix}-tsel-{u['id']}")
                    if st.button("加入", key=f"{key_prefix}-tadd-{u['id']}"):
                        ok = db.add_to_tactic(tid, u["id"])
                        st.toast("已加入戰術" if ok else "這個道具已經在戰術裡了")
        if extra_actions:
            with cols[2]:
                extra_actions(u)
