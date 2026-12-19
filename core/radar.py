"""雷達圖：遊戲世界座標 ↔ 雷達圖像素換算、落點分群、Plotly 圖表。

換算方式（和 CS2 地圖 overview 檔同一套公式）：
    圖片像素 x = (世界 x - pos_x) / scale
    圖片像素 y = (pos_y - 世界 y) / scale
這裡的像素是「目前使用的雷達圖本身」的像素，所以換了雷達圖就要重新校正。
（遊戲 overview 檔的參數只適用於遊戲原始 1024×1024 雷達圖。）
"""
import base64
import io
import json
import math
from functools import lru_cache
from pathlib import Path

import plotly.graph_objects as go

from .config import RADAR_JSON, ROOT, SIDE_COLORS, TYPE_COLORS, UTILITY_TYPES
from .getpos import coords

RADAR_SIZE = 1024

DEFAULT_RADAR = {
    "image": None,        # 例如 assets/radar/cache_callouts.jpg
    # 預設值只是佔位（CS:GO 舊版 de_cache overview 的數值），一定要到「雷達設定」頁校正
    "pos_x": -2000.0,
    "pos_y": 3250.0,
    "scale": 5.5,
    "confirmed": False,
}


def load_radar():
    if RADAR_JSON.exists():
        with open(RADAR_JSON, encoding="utf-8") as f:
            return {**DEFAULT_RADAR, **json.load(f)}
    return dict(DEFAULT_RADAR)


def save_radar(cfg):
    RADAR_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(RADAR_JSON, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")


def radar_image(cfg):
    """回傳 PIL Image；沒有設定或檔案不存在時回傳 None。"""
    if not cfg.get("image"):
        return None
    path = ROOT / cfg["image"]
    if not path.exists():
        return None
    from PIL import Image
    image = Image.open(path)
    image.load()          # 讀完就關檔，避免 Windows 上圖片檔被鎖住
    return image


@lru_cache(maxsize=4)
def _encode_file(path, mtime_ns):
    """把雷達圖壓成 WebP 的 data URI。mtime_ns 只用來在檔案更新後讓快取失效。"""
    from PIL import Image
    with Image.open(path) as im:
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "WEBP", quality=85)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def image_source(image):
    """給 Plotly 的底圖。直接丟 PIL 圖片會每次重新轉成很大的 PNG，網站會變慢。"""
    path = getattr(image, "filename", None)
    if not path:
        return image
    return _encode_file(path, Path(path).stat().st_mtime_ns)


def radar_size(image):
    """雷達圖的 (寬, 高)；沒有圖時用 1024×1024。"""
    return image.size if image is not None else (RADAR_SIZE, RADAR_SIZE)


def world_to_radar(x, y, cfg):
    return (x - cfg["pos_x"]) / cfg["scale"], (cfg["pos_y"] - y) / cfg["scale"]


def calibrate(world1, px1, world2, px2):
    """用兩個已知點反推 pos_x / pos_y / scale。

    world1/world2：遊戲座標 (x, y)；px1/px2：同一位置在雷達圖上的像素 (x, y)。
    """
    (wx1, wy1), (wx2, wy2) = world1, world2
    (px1x, px1y), (px2x, px2y) = px1, px2
    dpx = math.hypot(px2x - px1x, px2y - px1y)
    if dpx < 10:
        raise ValueError("兩個點在雷達上距離太近，請選相隔較遠的兩點")
    scale = math.hypot(wx2 - wx1, wy2 - wy1) / dpx
    pos_x = ((wx1 - px1x * scale) + (wx2 - px2x * scale)) / 2
    pos_y = ((wy1 + px1y * scale) + (wy2 + px2y * scale)) / 2
    return {"pos_x": round(pos_x, 2), "pos_y": round(pos_y, 2), "scale": round(scale, 4)}


def place(utils, cfg, size=(RADAR_SIZE, RADAR_SIZE)):
    """替每筆道具算出雷達位置。回傳 (有落點的, 沒座標的, 超出範圍的)。"""
    w, h = size

    def _in_bounds(px, py):
        return -20 <= px <= w + 20 and -20 <= py <= h + 20

    placed, missing, outside = [], [], []
    for u in utils:
        land = coords(u.get("land_setpos"))
        if not land:
            missing.append(u)
            continue
        lx, ly = world_to_radar(land[0], land[1], cfg)
        throw = coords(u.get("setpos"))
        tx, ty = world_to_radar(throw[0], throw[1], cfg) if throw else (None, None)
        if not _in_bounds(lx, ly):
            outside.append(u)
            continue
        placed.append({**u, "_lx": lx, "_ly": ly, "_tx": tx, "_ty": ty})
    return placed, missing, outside


def cluster_landings(placed, radius=16):
    """把同種類、落點相近（雷達上 radius 像素內）的道具合成一個落點。"""
    clusters = []
    for u in sorted(placed, key=lambda r: r["id"]):
        for c in clusters:
            if c["type"] == u["type"] and math.hypot(c["x"] - u["_lx"], c["y"] - u["_ly"]) <= radius:
                c["items"].append(u)
                n = len(c["items"])
                c["x"] += (u["_lx"] - c["x"]) / n
                c["y"] += (u["_ly"] - c["y"]) / n
                break
        else:
            clusters.append({"key": f"L|{u['type']}|{u['id']}", "type": u["type"],
                             "x": u["_lx"], "y": u["_ly"], "items": [u]})
    for c in clusters:
        targets = [it["target"] for it in c["items"] if it.get("target")]
        c["label"] = targets[0] if targets else c["items"][0]["name"]
    return clusters


def build_plan_figure(cfg, image, utils, height=520):
    """戰術路線圖：每個道具畫出起點、落點與虛線，數字是投擲順序。沒有座標的道具會略過。"""
    placed, _, _ = place(utils, cfg, radar_size(image))
    by_id = {u["id"]: u for u in placed}
    fig = build_figure(cfg, image, [], height=height)
    for n, u in enumerate(utils, start=1):
        p = by_id.get(u["id"])
        if not p:
            continue
        has_throw = p["_tx"] is not None
        if has_throw:
            fig.add_trace(go.Scatter(
                x=[p["_tx"], p["_lx"]], y=[p["_ty"], p["_ly"]], mode="lines+markers",
                line=dict(color="#e5e7eb", width=2, dash="dot"),
                marker=dict(size=[13, 0], color=SIDE_COLORS.get(p["side"], "#fff"),
                            line=dict(width=2, color="#111")),
                hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=[p["_lx"]], y=[p["_ly"]], mode="markers+text", text=[str(n)],
            textfont=dict(color="#111", size=13),
            marker=dict(size=26, color=TYPE_COLORS[p["type"]], line=dict(width=2, color="#111")),
            hovertext=[f"{n}. {p['name']}"], hoverinfo="text"))
    return fig


def build_figure(cfg, image, clusters, selected=None, selected_util=None, height=720,
                 marks=None):
    """selected：被點選的落點 cluster（顯示投擲起點與虛線）。
    marks：額外標記（校正／驗證用），[{x, y, label, color}]。"""
    fig = go.Figure()
    w, h = radar_size(image)

    if image is not None:
        fig.add_layout_image(dict(
            source=image_source(image), xref="x", yref="y", x=0, y=0,
            sizex=w, sizey=h, sizing="stretch", layer="below"))
    else:
        fig.add_annotation(x=w / 2, y=h / 2, showarrow=False,
                           text="尚未放入雷達圖<br>請到「雷達設定」頁上傳",
                           font=dict(size=20, color="#6b7280"))

    # 落點：依道具種類分 trace，方便圖例與顏色
    for t in UTILITY_TYPES:
        cs = [c for c in clusters if c["type"] == t]
        if not cs:
            continue
        dim = selected is not None
        fig.add_trace(go.Scatter(
            x=[c["x"] for c in cs], y=[c["y"] for c in cs],
            mode="markers+text",
            text=[str(len(c["items"])) if len(c["items"]) > 1 else "" for c in cs],
            textfont=dict(color="#111", size=11),
            marker=dict(
                size=[30 if selected and c["key"] == selected["key"] else 24 for c in cs],
                color=TYPE_COLORS[t],
                opacity=[1 if not dim or c["key"] == selected["key"] else 0.35 for c in cs],
                line=dict(width=2, color="#111")),
            customdata=[c["key"] for c in cs],
            hovertext=[f"{c['label']}（{len(c['items'])} 種丟法）" for c in cs],
            hoverinfo="text",
            name=UTILITY_TYPES[t],
        ))

    if selected:
        xs, ys = [], []
        for it in selected["items"]:
            if it["_tx"] is None:
                continue
            xs += [it["_tx"], selected["x"], None]
            ys += [it["_ty"], selected["y"], None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", hoverinfo="skip",
                                 line=dict(color="#e5e7eb", width=2, dash="dot"),
                                 showlegend=False))
        throws = [it for it in selected["items"] if it["_tx"] is not None]
        fig.add_trace(go.Scatter(
            x=[it["_tx"] for it in throws], y=[it["_ty"] for it in throws],
            mode="markers",
            marker=dict(
                size=[22 if it["id"] == selected_util else 17 for it in throws],
                color=[SIDE_COLORS.get(it["side"], "#fff") for it in throws],
                line=dict(width=[3 if it["id"] == selected_util else 2 for it in throws],
                          color=["#fff" if it["id"] == selected_util else "#111" for it in throws])),
            customdata=[f"U|{it['id']}" for it in throws],
            hovertext=[f"{it['name']}｜{it['side']}｜{it.get('throw_type') or ''}" for it in throws],
            hoverinfo="text",
            name="投擲起點",
            showlegend=False,
        ))

    if marks:
        fig.add_trace(go.Scatter(
            x=[m["x"] for m in marks], y=[m["y"] for m in marks], mode="markers+text",
            text=[m["label"] for m in marks], textposition="top center",
            textfont=dict(color="#fff", size=13),
            marker=dict(symbol="x", size=16, color=[m.get("color", "#f43f5e") for m in marks],
                        line=dict(width=2, color="#fff")),
            hoverinfo="skip", showlegend=False))

    fig.update_xaxes(range=[0, w], visible=False, showgrid=False, zeroline=False)
    fig.update_yaxes(range=[h, 0], visible=False, showgrid=False, zeroline=False,
                     scaleanchor="x", scaleratio=1)
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#1b1f26" if image is None else "rgba(0,0,0,0)",
        showlegend=False, hoverlabel=dict(bgcolor="#111827", font_color="#f9fafb"),
    )
    return fig
