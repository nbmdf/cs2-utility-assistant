"""解析 CS2 控制台 getpos 指令的輸出。

在遊戲中輸入 getpos 會得到類似：
    setpos -1234.500000 567.800000 -100.000000;setang -12.300000 45.600000 0.000000
這個模組把它拆成座標與角度，並能組回可直接貼進控制台的傳送指令。
"""
import re

_NUM = r"(-?\d+(?:\.\d+)?)"
_PATTERN = re.compile(
    rf"setpos\s+{_NUM}\s+{_NUM}\s+{_NUM}\s*;?\s*setang\s+{_NUM}\s+{_NUM}\s+{_NUM}",
    re.IGNORECASE,
)


def _fmt(values):
    # 保留兩位小數就足夠精準，也比較好讀
    return " ".join(f"{float(v):.2f}" for v in values)


def parse_getpos(text: str):
    """回傳 (setpos, setang) 字串；無法解析時回傳 (None, None)。"""
    if not text:
        return None, None
    m = _PATTERN.search(text)
    if not m:
        return None, None
    g = m.groups()
    return _fmt(g[:3]), _fmt(g[3:])


_SETPOS = re.compile(rf"setpos\s+{_NUM}\s+{_NUM}\s+{_NUM}", re.IGNORECASE)


def parse_setpos(text: str):
    """只取 setpos 的座標（落點用）；setang 可有可無。無法解析時回傳 None。"""
    if not text:
        return None
    m = _SETPOS.search(text)
    return _fmt(m.groups()) if m else None


def coords(value):
    """把 "x y z" 字串轉成 (x, y, z) 浮點數；空值回傳 None。"""
    if not value:
        return None
    try:
        parts = [float(v) for v in value.split()]
    except ValueError:
        return None
    return tuple(parts) if len(parts) == 3 else None


def teleport_command(setpos, setang):
    """組成可貼進 CS2 控制台的指令（需先 sv_cheats 1）。"""
    if not setpos or not setang:
        return None
    return f"setpos {setpos};setang {setang}"
