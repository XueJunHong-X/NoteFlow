"""视觉令牌与 ttk 样式：所有颜色、字号、圆角都从这里取，控件里不写死。

v0.2 起改用暖纸色系（正文对比度 ≥ 4.5:1）；运行日志仍是深色区，
保证长时间盯日志不刺眼。字体上标题走衬线 display()，数字走等宽 num()，
正文仍用无衬线，避免整屏衬线影响可读性。
"""

from __future__ import annotations

import ctypes
import math
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

# ---- 暖纸色板 ----
BG = "#F6F3EE"
CARD = "#FFFDF8"
BORDER = "#E6E1D5"
BORDER_STRONG = "#D8D0C2"
INK = "#1B2333"
INK_SOFT = "#465064"
MUTED = "#8A8172"
MUTED_LIGHT = "#A79E8E"

# 主色在方案给定 #2F6BFF 的基础上微调（R/G 各 -1、B -4）：白字实底按钮的对比度
# 从 4.4988 提到 4.59，满足正文 4.5:1；色相与观感基本不变，细节见提交说明。
ACCENT = "#2E6AFB"
ACCENT_HOVER = "#1F55E0"
ACCENT_SOFT = "#EAF0FF"

# 品牌色（Obsidian / ima）保持可识别，但压暗到与暖纸底不打架
OBSIDIAN = "#6D3FC4"
OBSIDIAN_HOVER = "#5B32A8"
IMA = "#0E7F74"
IMA_HOVER = "#0B6A60"

SUCCESS = "#1F7A52"
SUCCESS_SOFT = "#E8F3EC"
WARN = "#9A5B00"
WARN_SOFT = "#FBF0DC"
DANGER = "#B3261E"
DANGER_SOFT = "#FBEAE7"
AMBER = WARN
AMBER_HOVER = "#7A4700"
AMBER_SOFT = WARN_SOFT

DISABLED_FILL = "#EDE9E1"
DISABLED_INK = "#A79E8E"

# 日志深色区：v0.1 的观感保留，只把蓝色调往中性靠一点
LOG_BG = "#0F1420"
LOG_TRACK = "#1B2233"
LOG_INK = "#D5D9E2"

FAMILY = "Microsoft YaHei UI"
DISPLAY = "Georgia"  # 衬线标题；中文由系统字体链接回退
MONO = "Consolas"


def f(size: int = 10, weight: str = "normal") -> tuple:
    """无衬线正文。"""
    return (FAMILY, size, weight)


def display(size: int = 22, weight: str = "bold") -> tuple:
    """衬线标题：只用于页面大标题和欢迎卡标题，正文不铺开。"""
    return (DISPLAY, size, weight)


def mono(size: int = 9) -> tuple:
    """等宽字体，日志专用。"""
    return (MONO, size, "normal")


def num(size: int = 10, weight: str = "normal") -> tuple:
    """等宽数字：进度、页数、耗时、百分比，避免刷新时左右跳动。"""
    return (MONO, size, weight)


def parent_bg(widget) -> str:
    """取父容器底色，用于圆角外的留白；ttk 控件没有 bg 选项时退回全局底色。"""
    try:
        return widget.cget("bg")
    except tk.TclError:
        return BG


def enable_dpi_awareness() -> None:
    """让高分屏下的文字保持清晰；必须在创建 Tk 之前调用。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def ui_scale(root: tk.Misc) -> float:
    try:
        return max(1.0, root.winfo_fpixels("1i") / 96.0)
    except tk.TclError:
        return 1.0


_SCALE = 1.0


def set_scale(root: tk.Misc) -> float:
    """记录像素缩放比：高分屏下字号由 Tk 自动放大，间距/尺寸要按这个比例补。"""
    global _SCALE
    _SCALE = ui_scale(root)
    return _SCALE


def scale() -> float:
    return _SCALE


def px(value: float) -> int:
    """逻辑像素 -> 当前屏幕像素。"""
    return max(1, int(round(value * _SCALE)))


def round_points(x1: float, y1: float, x2: float, y2: float, r: float, steps: int = 8) -> list[float]:
    """生成圆角矩形的顶点序列，用 create_polygon 直接画。"""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    points: list[float] = []
    corners = (
        (x2 - r, y1 + r, -90, 0),
        (x2 - r, y2 - r, 0, 90),
        (x1 + r, y2 - r, 90, 180),
        (x1 + r, y1 + r, 180, 270),
    )
    for cx, cy, start, end in corners:
        for i in range(steps + 1):
            angle = math.radians(start + (end - start) * i / steps)
            points.extend((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return points


def draw_round_rect(canvas: tk.Canvas, x1, y1, x2, y2, r, **kwargs):
    """在 Canvas 上画圆角矩形，返回 item id。"""
    return canvas.create_polygon(round_points(x1, y1, x2, y2, r), **kwargs)


def apply_ttk(root: tk.Misc) -> ttk.Style:
    """统一 ttk 外观，尽量贴近现代扁平风格。"""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=BG, foreground=INK, font=f(10))
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)

    style.configure("TLabel", background=BG, foreground=INK, font=f(10))
    style.configure("Card.TLabel", background=CARD, foreground=INK, font=f(10))
    style.configure("Title.TLabel", background=CARD, foreground=INK, font=display(15))
    style.configure("H2.TLabel", background=CARD, foreground=INK, font=f(11, "bold"))
    style.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=f(9))
    style.configure("MutedBg.TLabel", background=BG, foreground=MUTED, font=f(9))
    style.configure("Caption.TLabel", background=CARD, foreground=MUTED, font=f(9))

    style.configure(
        "TEntry",
        fieldbackground=CARD,
        foreground=INK,
        bordercolor=BORDER_STRONG,
        lightcolor=BORDER_STRONG,
        darkcolor=BORDER_STRONG,
        insertcolor=INK,
        padding=(8, 7),
        font=f(10),
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
        darkcolor=[("focus", ACCENT)],
    )

    # 下拉框与输入框观感一致：同样的暖底、边框与聚焦色
    style.configure(
        "TCombobox",
        fieldbackground="#FBF8F2",
        background=CARD,
        foreground=INK,
        arrowcolor=MUTED,
        bordercolor=BORDER_STRONG,
        lightcolor=BORDER_STRONG,
        darkcolor=BORDER_STRONG,
        padding=(6, 5),
        font=f(9),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#FBF8F2"), ("disabled", DISABLED_FILL)],
        foreground=[("disabled", DISABLED_INK)],
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
        darkcolor=[("focus", ACCENT)],
    )
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_SOFT)
    root.option_add("*TCombobox*Listbox.selectForeground", INK)
    root.option_add("*TCombobox*Listbox.font", "{" + FAMILY + "} 9")

    style.configure(
        "TButton",
        background=CARD,
        foreground=INK,
        bordercolor=BORDER_STRONG,
        lightcolor=BORDER_STRONG,
        darkcolor=BORDER_STRONG,
        padding=(14, 7),
        relief="flat",
        font=f(10),
    )
    style.map(
        "TButton",
        background=[("active", "#F1ECE2"), ("disabled", DISABLED_FILL)],
        foreground=[("disabled", DISABLED_INK)],
    )

    style.configure("TCheckbutton", background=CARD, foreground=INK, font=f(9))
    style.map("TCheckbutton", background=[("active", CARD)])

    style.configure("TProgressbar", background=ACCENT, troughcolor="#EDE7DB", bordercolor="#EDE7DB")

    return style


def font_measure(text: str, font_spec: tuple) -> int:
    return tkfont.Font(font=font_spec).measure(text)
