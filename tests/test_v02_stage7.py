"""v0.2 第 7 阶段：体验评审 P1/P2 修复的纯数据层回归。

覆盖：
- 全失败 / 部分失败的状态文案与可解释失败计数
- status=partial 且 pages_ok==0 时历史清单显示「失败」
- 复盘页失败原因读取 failures.jsonl 末 5 条（倒序、容错、字段齐全）

运行：
    python -m unittest tests.test_v02_stage7 -v
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src import report
from src.controller import RunStats, batch_finish_message, format_failure_count


class FailureCountTests(unittest.TestCase):
    def test_format_failure_count_separates_files_and_pages(self) -> None:
        self.assertEqual(format_failure_count(1, 3), "1 个文件 / 3 页")
        self.assertEqual(format_failure_count(0, 3), "3 页")
        self.assertEqual(format_failure_count(2, 0), "2 个文件")
        self.assertEqual(format_failure_count(0, 0), "")

    def test_batch_finish_message_marks_all_failed_as_failed(self) -> None:
        all_failed = RunStats(files_failed=1, pages_failed=3, pages_ok=0)
        self.assertEqual(batch_finish_message(all_failed), "失败")

    def test_batch_finish_message_keeps_partial_failure_explainable(self) -> None:
        partial = RunStats(files_ok=1, files_failed=1, pages_ok=2, pages_failed=3)
        self.assertEqual(batch_finish_message(partial), "完成，但有 1 个文件 / 3 页失败")

    def test_batch_finish_message_keeps_completion_and_stop(self) -> None:
        self.assertEqual(batch_finish_message(RunStats(files_ok=2, pages_ok=4)), "完成")
        self.assertEqual(batch_finish_message(RunStats(), cancelled=True), "已停止")
        self.assertEqual(batch_finish_message(RunStats(), superseded=True), "已切换笔记库，旧任务已停止")


class FailureStatusLabelTests(unittest.TestCase):
    def test_partial_without_any_successful_page_is_failed(self) -> None:
        self.assertEqual(report.status_label("partial", 0), "失败")

    def test_partial_with_successful_pages_stays_partial(self) -> None:
        self.assertEqual(report.status_label("partial", 2), "部分完成")

    def test_failed_and_done_labels(self) -> None:
        self.assertEqual(report.status_label("failed", 0), "失败")
        self.assertEqual(report.status_label("done", 3), "done")

    def test_report_renders_partial_zero_pages_as_failed(self) -> None:
        data = {
            "month": "2026-12",
            "label": "2026年12月",
            "kpi": {},
            "trend": [],
            "courses": [],
            "calendar": {},
            "tags": [],
            "recent_failures": [
                {
                    "source_file": "高数.pdf",
                    "status": "partial",
                    "pages_ok": 0,
                    "pages_failed": 2,
                    "finished_at": "2026-12-18T10:00:00",
                    "notes": 0,
                }
            ],
        }
        markdown = report.render_markdown(data)
        self.assertIn("失败 · 2 页未完成", markdown)
        self.assertNotIn("部分完成 · 2 页未完成", markdown)
        html = report.render_html(data)
        self.assertIn("失败 · 2 页未完成", html)


class FailureLogReadTests(unittest.TestCase):
    def _write(self, path: Path, records: list) -> None:
        lines = []
        for record in records:
            lines.append(record if isinstance(record, str) else json.dumps(record, ensure_ascii=False))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_reads_last_five_in_reverse_order_and_skips_broken_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "failures.jsonl"
            records = [
                {
                    "time": f"2026-12-18T10:00:0{index}",
                    "source": f"C:/inbox/{index}.png",
                    "page": index,
                    "stage": "recognize_text",
                    "error": f"TimeoutError: 第 {index} 页超时",
                }
                for index in range(8)
            ]
            # 插一条损坏行，确认读取时跳过而不是整份失败
            records.insert(1, "{not-json")
            self._write(path, records)

            items = report.read_recent_failure_log(path, 5)
            self.assertEqual(len(items), 5)
            self.assertEqual(items[0]["time"], "2026-12-18T10:00:07")
            self.assertEqual(items[-1]["time"], "2026-12-18T10:00:03")
            self.assertEqual(items[0]["stage"], "recognize_text")
            self.assertEqual(items[0]["message"], "TimeoutError: 第 7 页超时")
            self.assertEqual(items[0]["page"], 7)
            self.assertIn("7.png", items[0]["source"])

    def test_items_are_sorted_by_time_desc_even_if_file_order_differs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "failures.jsonl"
            records = [
                {"time": "2026-12-18T10:00:01", "source": "a.png", "stage": "load", "error": "e1"},
                {"time": "2026-12-18T10:00:03", "source": "c.png", "stage": "load", "error": "e3"},
                {"time": "2026-12-18T10:00:02", "source": "b.png", "stage": "load", "error": "e2"},
            ]
            self._write(path, records)

            items = report.read_recent_failure_log(path, 3)
            self.assertEqual([item["time"] for item in items], [
                "2026-12-18T10:00:03",
                "2026-12-18T10:00:02",
                "2026-12-18T10:00:01",
            ])

    def test_missing_or_empty_file_returns_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.jsonl"
            self.assertEqual(report.read_recent_failure_log(missing, 5), [])
            empty = Path(tmp) / "empty.jsonl"
            empty.write_text("", encoding="utf-8")
            self.assertEqual(report.read_recent_failure_log(empty, 5), [])


if __name__ == "__main__":
    unittest.main()
