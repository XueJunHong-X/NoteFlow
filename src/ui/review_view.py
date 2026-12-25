"""复盘视图：月份选择、KPI、趋势、课程分布、日历热力、Top 5 与失败入口。

本模块只做「视图 + 数据组装」：
- 数据全部来自 :mod:`src.report`，不读写 vault，不新建数据库；
- 只依赖 tkinter / ttk 与项目现有控件，不引入新的 GUI 依赖；
- 导出 Markdown 直接落盘；打印 / PDF 交给浏览器（生成 HTML + window.print）。

Linux 容器没有 tkinter，本文件用 compileall / py_compile 验证语法；
数据层（src.report）由 unittest 单独覆盖。
"""

from __future__ import annotations

import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable

import tkinter as tk
from tkinter import filedialog, messagebox

from src import report as report_mod

from . import theme as T
from .widgets import Card, EmptyState, ErrorState, RoundButton, ScrollFrame, Tooltip, elide

HEAT_COLORS = {
    0: ("#F1ECE2", T.MUTED),
    1: ("#DCE7FF", T.INK_SOFT),
    2: ("#C7D8FF", T.INK_SOFT),
    3: ("#9DBBFF", "#10224F"),
    4: (T.ACCENT, "#FFFFFF"),
}


def _fmt_confidence(value, status: str = "") -> str:
    if value is not None:
        try:
            return f"{float(value) * 100:.1f}%"
        except (TypeError, ValueError):
            pass
    return "不支持" if status == "unsupported" else "暂无数据"


def _source_name(source) -> str:
    """失败记录的 source 可能是完整路径；列表只显示文件名。"""
    text = str(source or "未知来源")
    return text.replace("\\", "/").rsplit("/", 1)[-1] or text


def _clock(value) -> str:
    """ISO 时间只保留时分秒；格式不认识时原样返回。"""
    text = str(value or "")
    return text[11:19] if len(text) >= 19 else text


class ReviewView(tk.Frame):
    """复盘页：所有数据通过 getter 取当前配置，刷新时重新组装。"""

    def __init__(
        self,
        master,
        *,
        vault_getter: Callable[[], Path],
        manifest_dir_getter: Callable[[], Path] | None = None,
        failure_log_getter: Callable[[], Path] | None = None,
        on_open_failures: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master, bg=T.BG)
        self._vault_getter = vault_getter
        self._manifest_dir_getter = manifest_dir_getter
        self._failure_log_getter = failure_log_getter
        self._on_open_failures = on_open_failures
        self._month = datetime.now().strftime("%Y-%m")
        self._report: dict | None = None
        self._trend_canvas: tk.Canvas | None = None
        self._build()
        self.refresh()

    # ================= 骨架 =================

    def _build(self) -> None:
        head_card = Card(self, padding=18)
        head_card.pack(fill="x")
        head = head_card.body

        title_row = tk.Frame(head, bg=T.CARD)
        title_row.pack(fill="x")
        tk.Label(title_row, text="月度复盘", bg=T.CARD, fg=T.INK, font=T.display(20), anchor="w").pack(side="left")
        tk.Label(
            title_row,
            text="只读汇总 · 不修改笔记",
            bg=T.SUCCESS_SOFT,
            fg=T.SUCCESS,
            font=T.f(8),
            padx=T.px(8),
            pady=T.px(2),
        ).pack(side="left", padx=(T.px(10), 0))

        actions = tk.Frame(title_row, bg=T.CARD)
        actions.pack(side="right")
        RoundButton(
            actions, "导出 Markdown", command=self._export_markdown, kind="soft", height=30, font_size=9, padx=10
        ).pack(side="right", padx=(T.px(6), 0))
        RoundButton(
            actions, "打印 / PDF", command=self._print_html, kind="secondary", height=30, font_size=9, padx=10
        ).pack(side="right")

        tk.Label(
            head,
            text="把本月处理过的内容重新过一遍：数量、课程分布、活跃日历与失败入口。",
            bg=T.CARD,
            fg=T.INK_SOFT,
            font=T.f(9),
            anchor="w",
        ).pack(fill="x", pady=(T.px(4), T.px(12)))

        month_row = tk.Frame(head, bg=T.CARD)
        month_row.pack(fill="x")
        RoundButton(month_row, "上月", command=lambda: self._change_month(-1), kind="ghost", height=28, font_size=9, padx=10).pack(
            side="left"
        )
        self._month_label = tk.Label(
            month_row, text=report_mod.month_label(self._month), bg=T.CARD, fg=T.INK, font=T.num(11, "bold"), width=12
        )
        self._month_label.pack(side="left", padx=(T.px(8), T.px(8)))
        RoundButton(month_row, "下月", command=lambda: self._change_month(1), kind="ghost", height=28, font_size=9, padx=10).pack(
            side="left"
        )
        RoundButton(
            month_row, "回到本月", command=self._go_current_month, kind="ghost", height=28, font_size=9, padx=10
        ).pack(side="left", padx=(T.px(8), 0))
        self._status_label = tk.Label(month_row, text="", bg=T.CARD, fg=T.MUTED, font=T.f(8), anchor="e")
        self._status_label.pack(side="right")

        self._scroll = ScrollFrame(self)
        self._scroll.pack(fill="both", expand=True, pady=(T.px(12), 0))
        self._content = self._scroll.body

    # ================= 月份与刷新 =================

    def _change_month(self, delta: int) -> None:
        self._month = report_mod.shift_month(self._month, delta)
        self.refresh()

    def _go_current_month(self) -> None:
        self._month = datetime.now().strftime("%Y-%m")
        self.refresh()

    def refresh(self) -> None:
        """重新读取 vault 并重建视图；失败时显示可重试的错误态。"""
        if not self.winfo_exists():
            return
        vault = Path(self._vault_getter()).expanduser()
        manifest_dir = Path(self._manifest_dir_getter()).expanduser() if self._manifest_dir_getter else None
        try:
            self._report = report_mod.build_monthly(vault, self._month, manifest_dir=manifest_dir)
        except Exception as exc:  # 复盘失败不能拖垮主界面
            self._report = None
            self._render_error(str(exc))
            return
        self._month_label.configure(text=report_mod.month_label(self._month))
        total = (self._report.get("totals") or {}).get("notes", 0)
        suffix = "" if vault.is_dir() else " · vault 不存在"
        self._status_label.configure(text=f"vault 共 {total} 篇笔记{suffix}")
        self._render_report()

    # ================= 渲染 =================

    def _clear_content(self) -> None:
        for child in self._content.winfo_children():
            child.destroy()
        self._trend_canvas = None

    def _render_error(self, detail: str) -> None:
        self._clear_content()
        self._month_label.configure(text=report_mod.month_label(self._month))
        self._status_label.configure(text="读取失败")
        ErrorState(
            self._content,
            title="月度复盘读取失败",
            detail=detail or "未知错误",
            on_retry=self.refresh,
            bg=T.BG,
        ).pack(fill="x", pady=(T.px(4), 0))

    def _render_report(self) -> None:
        self._clear_content()
        report = self._report or {}
        kpi = report.get("kpi") or {}

        kpi_row = tk.Frame(self._content, bg=T.BG)
        kpi_row.pack(fill="x")
        cards = [
            ("笔记数", str(kpi.get("notes", 0)), "本月归档的笔记"),
            ("页面数", str(kpi.get("pages", 0)), "本月处理的页面总数"),
            (
                "平均置信度",
                _fmt_confidence(kpi.get("avg_confidence"), kpi.get("confidence_status")),
                "仅统计历史真实数值；当前版本不提供置信度",
            ),
            ("处理天数", f"{kpi.get('processing_days', 0)} 天", f"复习 {kpi.get('review_days', 0)} 天"),
        ]
        for index, (label, value, hint) in enumerate(cards):
            kpi_row.grid_columnconfigure(index, weight=1, uniform="kpi")
            card = Card(kpi_row, padding=14)
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else T.px(8), 0))
            tk.Label(card.body, text=value, bg=T.CARD, fg=T.INK, font=T.num(22, "bold"), anchor="w").pack(fill="x")
            tk.Label(card.body, text=label, bg=T.CARD, fg=T.INK, font=T.f(10, "bold"), anchor="w").pack(fill="x")
            tk.Label(card.body, text=hint, bg=T.CARD, fg=T.MUTED, font=T.f(9), anchor="w").pack(fill="x")

        self._render_trend()
        self._render_middle()
        self._render_bottom()

        if int(kpi.get("notes", 0) or 0) == 0:
            empty = Card(self._content, padding=18)
            empty.pack(fill="x", pady=(T.px(12), 0))
            EmptyState(
                empty.body,
                title="这个月还没有笔记",
                hint="换个月份看看，或回收件箱处理一批笔记；空月份也会生成零值报告。",
                bg=T.CARD,
            ).pack(fill="x")

    def _render_trend(self) -> None:
        card = Card(self._content, padding=16)
        card.pack(fill="x", pady=(T.px(12), 0))
        head = tk.Frame(card.body, bg=T.CARD)
        head.pack(fill="x")
        tk.Label(head, text="近 6 个月", bg=T.CARD, fg=T.INK, font=T.f(11, "bold")).pack(side="left")
        tk.Label(head, text="笔记数", bg=T.CARD, fg=T.MUTED, font=T.f(8)).pack(side="left", padx=(T.px(8), 0))
        self._trend_canvas = tk.Canvas(card.body, height=T.px(150), bg=T.CARD, highlightthickness=0, bd=0)
        self._trend_canvas.pack(fill="x", pady=(T.px(8), 0))
        self._trend_canvas.bind("<Configure>", lambda _event: self._draw_trend())

    def _draw_trend(self) -> None:
        canvas = self._trend_canvas
        if canvas is None or self._report is None:
            return
        trend = self._report.get("trend") or []
        canvas.delete("all")
        width = max(canvas.winfo_width(), T.px(320))
        height = max(canvas.winfo_height(), T.px(120))
        pad_left, pad_right, pad_top, pad_bottom = T.px(8), T.px(8), T.px(18), T.px(22)
        plot_width = width - pad_left - pad_right
        plot_height = height - pad_top - pad_bottom
        if plot_width <= 0 or plot_height <= 0 or not trend:
            return

        maximum = max((int(item.get("count", 0) or 0) for item in trend), default=0)
        base_y = pad_top + plot_height
        canvas.create_line(pad_left, base_y, width - pad_right, base_y, fill=T.BORDER_STRONG)
        slot = plot_width / len(trend)
        bar_width = max(T.px(14), slot * 0.46)
        for index, item in enumerate(trend):
            count = int(item.get("count", 0) or 0)
            ratio = 0 if maximum <= 0 else count / maximum
            bar_height = max(T.px(2), ratio * (plot_height - T.px(8)))
            center = pad_left + slot * (index + 0.5)
            x1, x2 = center - bar_width / 2, center + bar_width / 2
            color = T.ACCENT if item.get("selected") else T.ACCENT_SOFT
            T.draw_round_rect(canvas, x1, base_y - bar_height, x2, base_y, T.px(4), fill=color, outline="")
            canvas.create_text(center, base_y - bar_height - T.px(8), text=str(count), fill=T.INK_SOFT, font=T.num(8))
            label = str(item.get("month", ""))[5:] or str(item.get("label", ""))
            canvas.create_text(center, base_y + T.px(10), text=label, fill=T.MUTED, font=T.f(8))
            if item.get("selected"):
                canvas.create_text(
                    center, base_y + T.px(19), text="本月", fill=T.ACCENT_HOVER, font=T.f(8, "bold")
                )

    def _render_middle(self) -> None:
        row = tk.Frame(self._content, bg=T.BG)
        row.pack(fill="x", pady=(T.px(12), 0))
        row.grid_columnconfigure(0, weight=3, uniform="middle")
        row.grid_columnconfigure(1, weight=2, uniform="middle")

        course_card = Card(row, padding=16)
        course_card.grid(row=0, column=0, sticky="nsew", padx=(0, T.px(8)))
        tk.Label(course_card.body, text="课程分布", bg=T.CARD, fg=T.INK, font=T.f(11, "bold"), anchor="w").pack(fill="x")
        courses = (self._report or {}).get("courses") or []
        if not courses:
            tk.Label(
                course_card.body, text="本月暂无课程数据。", bg=T.CARD, fg=T.MUTED, font=T.f(9), anchor="w"
            ).pack(fill="x", pady=(T.px(8), 0))
        for item in courses[:10]:
            self._course_row(course_card.body, item)
        if len(courses) > 10:
            tk.Label(
                course_card.body,
                text=f"另有 {len(courses) - 10} 门课程未展开",
                bg=T.CARD,
                fg=T.MUTED,
                font=T.f(8),
                anchor="w",
            ).pack(fill="x", pady=(T.px(4), 0))

        calendar_card = Card(row, padding=16)
        calendar_card.grid(row=0, column=1, sticky="nsew")
        self._render_calendar(calendar_card.body)

    def _course_row(self, parent, item: dict) -> None:
        row = tk.Frame(parent, bg=T.CARD)
        row.pack(fill="x", pady=(T.px(7), 0))
        name = str(item.get("name", "未分类"))
        label = tk.Label(row, text=elide(name, 12), bg=T.CARD, fg=T.INK_SOFT, font=T.f(9), anchor="w", width=12)
        label.pack(side="left")
        Tooltip(label, name)
        track = tk.Canvas(row, height=T.px(10), bg=T.CARD, highlightthickness=0, bd=0)
        track.pack(side="left", fill="x", expand=True, padx=(T.px(8), T.px(8)))
        percent = float(item.get("percent", 0) or 0)
        track.bind(
            "<Configure>",
            lambda event, canvas=track, value=percent: self._draw_course_bar(canvas, value),
        )
        tk.Label(
            row, text=str(item.get("count", 0)), bg=T.CARD, fg=T.INK_SOFT, font=T.num(9), width=3, anchor="e"
        ).pack(side="right")

    def _draw_course_bar(self, canvas: tk.Canvas, percent: float) -> None:
        canvas.delete("all")
        width = max(canvas.winfo_width(), T.px(10))
        height = max(canvas.winfo_height(), T.px(8))
        canvas.create_rectangle(0, 0, width, height, fill="#F1ECE2", outline="")
        fill_width = max(T.px(2), width * max(0.0, min(percent, 100.0)) / 100.0)
        T.draw_round_rect(canvas, 0, 0, fill_width, height, T.px(4), fill=T.ACCENT, outline="")

    def _render_calendar(self, parent) -> None:
        tk.Label(parent, text="日历热力", bg=T.CARD, fg=T.INK, font=T.f(11, "bold"), anchor="w").pack(fill="x")
        calendar_data = (self._report or {}).get("calendar") or {}
        days = calendar_data.get("days") or []
        grid = tk.Frame(parent, bg=T.CARD)
        grid.pack(fill="x", pady=(T.px(8), 0))
        for column in range(7):
            grid.grid_columnconfigure(column, weight=1, uniform="day")

        for column, name in enumerate(("一", "二", "三", "四", "五", "六", "日")):
            tk.Label(grid, text=name, bg=T.CARD, fg=T.MUTED, font=T.f(8)).grid(
                row=0, column=column, sticky="ew", pady=(0, T.px(2))
            )

        first_weekday = int(calendar_data.get("first_weekday", 0) or 0)
        row_index, column_index = 0, first_weekday
        for item in days:
            count = int(item.get("count", 0) or 0)
            fill, ink = HEAT_COLORS.get(int(item.get("level", 0) or 0), HEAT_COLORS[0])
            text = str(item.get("day", "")) if count == 0 else f"{item.get('day', '')}\n{count}"
            cell = tk.Label(
                grid,
                text=text,
                bg=fill,
                fg=ink,
                font=T.num(8),
                width=4,
                height=2,
                bd=0,
                justify="center",
            )
            cell.grid(row=row_index + 1, column=column_index, sticky="nsew", padx=T.px(1), pady=T.px(1))
            Tooltip(cell, f"{item.get('date', '')}：{count} 篇笔记")
            column_index += 1
            if column_index >= 7:
                column_index = 0
                row_index += 1

        legend = tk.Frame(parent, bg=T.CARD)
        legend.pack(fill="x", pady=(T.px(6), 0))
        tk.Label(legend, text="少", bg=T.CARD, fg=T.MUTED, font=T.f(8)).pack(side="left")
        for level in range(5):
            fill, _ink = HEAT_COLORS[level]
            swatch = tk.Frame(legend, bg=fill, width=T.px(12), height=T.px(12))
            swatch.pack(side="left", padx=T.px(2))
        tk.Label(legend, text="多", bg=T.CARD, fg=T.MUTED, font=T.f(8)).pack(side="left", padx=(T.px(2), 0))

    def _render_bottom(self) -> None:
        row = tk.Frame(self._content, bg=T.BG)
        row.pack(fill="x", pady=(T.px(12), T.px(4)))
        row.grid_columnconfigure(0, weight=1, uniform="bottom")
        row.grid_columnconfigure(1, weight=1, uniform="bottom")

        tags_card = Card(row, padding=16)
        tags_card.grid(row=0, column=0, sticky="nsew", padx=(0, T.px(8)))
        tk.Label(tags_card.body, text="Top 5 标签", bg=T.CARD, fg=T.INK, font=T.f(11, "bold"), anchor="w").pack(fill="x")
        tags = (self._report or {}).get("tags") or []
        if not tags:
            tk.Label(
                tags_card.body, text="本月暂无标签数据。", bg=T.CARD, fg=T.MUTED, font=T.f(9), anchor="w"
            ).pack(fill="x", pady=(T.px(8), 0))
        for index, item in enumerate(tags, start=1):
            line = tk.Frame(tags_card.body, bg=T.CARD)
            line.pack(fill="x", pady=(T.px(7), 0))
            tk.Label(line, text=f"{index:02d}", bg=T.CARD, fg=T.MUTED, font=T.num(8), width=3, anchor="w").pack(side="left")
            tk.Label(
                line, text=f"#{item.get('tag', '')}", bg=T.CARD, fg=T.INK_SOFT, font=T.f(9), anchor="w"
            ).pack(side="left", fill="x", expand=True)
            tk.Label(
                line, text=f"{item.get('count', 0)} 篇", bg=T.CARD, fg=T.INK_SOFT, font=T.num(8), anchor="e"
            ).pack(side="right")

        fail_card = Card(row, padding=16)
        fail_card.grid(row=0, column=1, sticky="nsew")
        fail_head = tk.Frame(fail_card.body, bg=T.CARD)
        fail_head.pack(fill="x")
        tk.Label(fail_head, text="最近失败", bg=T.CARD, fg=T.INK, font=T.f(11, "bold")).pack(side="left")
        if self._on_open_failures is not None:
            RoundButton(
                fail_head, "打开记录", command=self._open_failures, kind="ghost", height=26, font_size=8, padx=10
            ).pack(side="right")

        failures = (self._report or {}).get("recent_failures") or []
        log_items = self._recent_failure_log()
        if not failures and not log_items:
            tk.Label(
                fail_card.body, text="本月没有失败记录。", bg=T.CARD, fg=T.MUTED, font=T.f(9), anchor="w"
            ).pack(fill="x", pady=(T.px(8), 0))
        for item in failures:
            line = tk.Frame(fail_card.body, bg=T.CARD)
            line.pack(fill="x", pady=(T.px(7), 0))
            name = str(item.get("source_file", "未知来源"))
            label = tk.Label(
                line, text=elide(name, 22), bg=T.CARD, fg=T.INK_SOFT, font=T.f(9), anchor="w", width=22
            )
            label.pack(side="left")
            Tooltip(label, f"{item.get('finished_at', '')} · {name}")
            status = report_mod.status_label(item.get("status", ""), item.get("pages_ok"))
            tk.Label(
                line,
                text=f"{status} · {item.get('pages_failed', 0)} 页未完成",
                bg=T.CARD,
                fg=T.DANGER,
                font=T.f(9),
                anchor="e",
            ).pack(side="right")

        if log_items:
            tk.Label(
                fail_card.body,
                text="失败原因（failures.jsonl 最近 5 条）",
                bg=T.CARD,
                fg=T.INK,
                font=T.f(9, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(T.px(10), 0))
            for item in log_items:
                row = tk.Frame(fail_card.body, bg=T.CARD)
                row.pack(fill="x", pady=(T.px(6), 0))
                name = _source_name(item.get("source"))
                page = item.get("page")
                head_text = f"{_clock(item.get('time'))} · {name}"
                if page:
                    head_text += f" · 第 {page} 页"
                head = tk.Label(
                    row, text=elide(head_text, 40), bg=T.CARD, fg=T.INK_SOFT, font=T.f(9), anchor="w"
                )
                head.pack(fill="x")
                Tooltip(head, f"{item.get('time', '')} · {item.get('source', '')}")
                tk.Label(
                    row,
                    text=f"{item.get('stage', '')} · {item.get('message', '')}",
                    bg=T.CARD,
                    fg=T.INK_SOFT,
                    font=T.f(9),
                    anchor="w",
                    justify="left",
                    wraplength=T.px(300),
                ).pack(fill="x")

        failure_path = self._failure_log_path()
        if failure_path is not None:
            link = tk.Label(
                fail_card.body,
                text="完整记录见 failures.jsonl",
                bg=T.CARD,
                fg=T.ACCENT_HOVER,
                font=T.f(9),
                anchor="w",
                cursor="hand2",
            )
            link.pack(fill="x", pady=(T.px(8), 0))
            link.bind("<Button-1>", lambda _event: self._open_failures())
            Tooltip(link, str(failure_path))

    def _failure_log_path(self) -> Path | None:
        if self._failure_log_getter is None:
            return None
        try:
            return Path(self._failure_log_getter()).expanduser()
        except (TypeError, ValueError):
            return None

    def _recent_failure_log(self) -> list[dict]:
        path = self._failure_log_path()
        if path is None:
            return []
        return report_mod.read_recent_failure_log(path, 5)

    def _open_failures(self) -> None:
        if self._on_open_failures is not None:
            self._on_open_failures()

    # ================= 导出 =================

    def _export_markdown(self) -> None:
        if self._report is None:
            messagebox.showinfo("导出月度复盘", "当前没有可导出的报告。", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="导出月度复盘（Markdown）",
            defaultextension=".md",
            initialfile=f"NoteFlow-复盘-{self._month}.md",
            filetypes=[("Markdown", "*.md"), ("所有文件", "*.*")],
        )
        if not target:
            return
        vault = Path(self._vault_getter()).expanduser()
        try:
            if Path(target).resolve().is_relative_to(vault.resolve()):
                messagebox.showwarning(
                    "不能写入笔记库",
                    "复盘是只读的，导出文件请保存到 vault 之外的目录。",
                    parent=self,
                )
                return
        except OSError:
            pass
        try:
            path = report_mod.write_markdown(self._report, Path(target))
        except OSError as exc:
            messagebox.showerror("导出失败", f"写入失败：{target}\n{exc}", parent=self)
            return
        messagebox.showinfo("导出完成", f"已导出：{path}", parent=self)

    def _print_html(self) -> None:
        if self._report is None:
            messagebox.showinfo("打印 / PDF", "当前没有可导出的报告。", parent=self)
            return
        target = Path(tempfile.gettempdir()) / f"noteflow-review-{self._month}.html"
        try:
            report_mod.write_html(self._report, target)
        except OSError as exc:
            messagebox.showerror("生成 HTML 失败", f"写入失败：{target}\n{exc}", parent=self)
            return
        try:
            opened = webbrowser.open(target.resolve().as_uri())
        except Exception:
            opened = False
        if not opened:
            messagebox.showinfo(
                "HTML 已生成",
                f"浏览器未能自动打开，请手动打开：\n{target}",
                parent=self,
            )
