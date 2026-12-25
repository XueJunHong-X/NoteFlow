"""月度复盘数据层测试：空月份、跨年、缺字段、损坏笔记与只读约束。

运行：
    python -m unittest tests.test_report -v
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src import report


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.manifests = self.root / "manifests"
        self.manifests.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_note(self, name: str, fields: list[str], body: str = "# 标题\n") -> Path:
        path = self.vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "---\n" + "\n".join(fields) + "\n---\n\n" + body
        path.write_text(text, encoding="utf-8")
        return path

    def _write_manifest(self, source_id: str, note: Path, **overrides) -> Path:
        payload = {
            "schema": 2,
            "source_id": source_id,
            "source_file": "高等数学.pdf",
            "source_size": 10,
            "source_mtime_ns": 1,
            "source_sha256": "abc",
            "source_type": "pdf",
            "recognition_mode": "real",
            "pages_total": 2,
            "pages_ok": 1,
            "pages_failed": 1,
            "status": "partial",
            "started_at": "2026-12-01T09:00:00",
            "finished_at": "2026-12-01T09:01:00",
            "vault_dir": str(self.vault),
            "notes": [str(note)],
            "pages": [
                {"index": 1, "note": str(note), "status": "ok", "confidence": 0.9, "model": "m"},
                {"index": 2, "note": "", "status": "failed", "confidence": None, "model": "m"},
            ],
            "app_version": "0.2.0",
        }
        payload.update(overrides)
        path = self.manifests / f"{source_id}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    # ---------------- 基础容错 ----------------

    def test_empty_month_returns_renderable_zero_report(self) -> None:
        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 0)
        self.assertEqual(data["kpi"]["pages"], 0)
        self.assertIsNone(data["kpi"]["avg_confidence"])
        self.assertEqual(data["kpi"]["processing_days"], 0)
        self.assertEqual(len(data["calendar"]["days"]), 31)
        self.assertEqual(len(data["trend"]), 6)

        markdown = report.render_markdown(data)
        self.assertIn("NoteFlow 月度复盘 · 2026年12月", markdown)
        self.assertIn("本月暂无课程数据", markdown)
        self.assertIn("本月没有失败记录", markdown)

        html = report.render_html(data)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("@media print", html)
        self.assertIn("2026年12月", html)

    def test_invalid_month_raises_value_error(self) -> None:
        for month in ("2026-13", "2026-1", "2026/12", ""):
            with self.assertRaises(ValueError):
                report.build_monthly(self.vault, month)

    def test_month_label_and_shift_across_year(self) -> None:
        self.assertEqual(report.month_label("2026-01"), "2026年1月")
        self.assertEqual(report.shift_month("2026-01", -1), "2025-12")
        self.assertEqual(report.shift_month("2025-12", 1), "2026-01")
        self.assertEqual(report.shift_month("2026-01", -13), "2024-12")
        self.assertEqual(report.shift_month("2026-12", 1), "2027-01")
        with self.assertRaises(ValueError):
            report.shift_month("2026", 1)

    def test_cross_year_trend_and_month_filter(self) -> None:
        self._write_note("a.md", ['title: "A"', 'course: "数学"', "created: 2025-12-15T09:00:00"])
        self._write_note("b.md", ['title: "B"', 'course: "数学"', "created: 2026-01-10T09:00:00"])
        self._write_note("c.md", ['title: "C"', 'course: "物理"', "created: 2026-02-01T09:00:00"])

        data = report.build_monthly(self.vault, "2026-01")
        self.assertEqual(data["kpi"]["notes"], 1)
        self.assertEqual([item["month"] for item in data["trend"]], [
            "2025-08", "2025-09", "2025-10", "2025-11", "2025-12", "2026-01",
        ])
        trend = {item["month"]: item["count"] for item in data["trend"]}
        self.assertEqual(trend["2025-12"], 1)
        self.assertEqual(trend["2026-01"], 1)
        self.assertNotIn("2026-02", trend)
        self.assertTrue(data["trend"][-1]["selected"])
        self.assertEqual(data["calendar"]["first_weekday"], 3)  # 2026-01-01 是周四

    def test_missing_fields_and_corrupt_note_do_not_crash(self) -> None:
        # 完全没有 frontmatter
        (self.vault / "no-frontmatter.md").write_text("# 只有正文\n", encoding="utf-8")
        # frontmatter 缺 created / course / tags
        self._write_note("partial.md", ['title: "缺字段"'])
        # 非法 UTF-8，应被跳过
        (self.vault / "broken.md").write_bytes(b"---\ntitle: \xff\xfe\n---\n")

        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 0)
        self.assertEqual(data["totals"]["notes"], 2)
        self.assertEqual(data["totals"]["notes_without_date"], 2)
        self.assertIn("本月暂无", report.render_markdown(data))

    def test_inline_tags_are_parsed_not_split(self) -> None:
        note = self._write_note(
            "高等数学/导数.md",
            [
                'title: "导数"',
                'course: "高等数学"',
                "created: 2026-12-02T09:00:00",
                "tags: [笔记, 高等数学]",
            ],
        )
        self.assertTrue(note.exists())

        data = report.build_monthly(self.vault, "2026-12")
        tags = {item["tag"]: item["count"] for item in data["tags"]}
        self.assertEqual(tags.get("笔记"), 1)
        self.assertEqual(tags.get("高等数学"), 1)
        for key in tags:
            self.assertNotIn(key, ("[", "]", "笔", "记"))

    def test_manifest_confidence_pages_and_failures(self) -> None:
        note = self._write_note(
            "高等数学/极限.md",
            [
                'title: "极限"',
                'course: "高等数学"',
                'source_file: "高等数学.pdf"',
                "created: 2026-12-03T09:00:00",
            ],
        )
        self._write_manifest("sid-1", note)

        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 1)
        self.assertEqual(data["kpi"]["pages"], 1)  # 来自清单 pages_ok，而不是笔记数
        self.assertAlmostEqual(data["kpi"]["avg_confidence"], 0.9)
        self.assertEqual(len(data["recent_failures"]), 1)
        self.assertEqual(data["recent_failures"][0]["status"], "partial")
        self.assertEqual(data["recent_failures"][0]["pages_failed"], 1)
        self.assertEqual(data["recent_failures"][0]["source_file"], "高等数学.pdf")

    def test_broken_manifest_is_skipped(self) -> None:
        self._write_note("a.md", ['title: "A"', "created: 2026-12-04T09:00:00"])
        (self.manifests / "bad.json").write_text("{not-json", encoding="utf-8")
        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 1)
        self.assertEqual(data["kpi"]["pages"], 1)

    # ---------------- 只读约束 ----------------

    def test_vault_and_manifest_are_not_modified(self) -> None:
        note = self._write_note(
            "高等数学/只读.md",
            [
                'title: "只读"',
                'course: "高等数学"',
                "created: 2026-12-05T09:00:00",
                "tags: [笔记]",
            ],
        )
        # schema 1 清单：如果误用 manifest.read_manifest 会被迁移重写，这里必须保持原样
        manifest_path = self.manifests / "legacy.json"
        legacy = {
            "schema": 1,
            "source_id": "legacy",
            "source_file": "旧笔记.pdf",
            "status": "complete",
            "started_at": "2026-12-05T09:00:00",
            "finished_at": "2026-12-05T09:01:00",
            "notes": [str(note)],
            "vault_dir": str(self.vault),
        }
        manifest_path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")

        snapshot = {
            path: (path.read_bytes(), path.stat().st_mtime_ns)
            for path in sorted(self.root.rglob("*"))
            if path.is_file()
        }

        data = report.build_monthly(self.vault, "2026-12")
        report.render_markdown(data)
        report.render_html(data)

        for path, (content, mtime) in snapshot.items():
            self.assertTrue(path.exists(), f"文件被删除：{path}")
            self.assertEqual(path.read_bytes(), content, f"文件内容被修改：{path}")
            self.assertEqual(path.stat().st_mtime_ns, mtime, f"文件 mtime 被修改：{path}")
        # 旧清单仍是 schema 1，说明报告没有触发迁移写盘
        self.assertEqual(json.loads(manifest_path.read_text(encoding="utf-8"))["schema"], 1)

    def test_write_markdown_and_html_outside_vault(self) -> None:
        note = self._write_note("a.md", ['title: "A"', "created: 2026-12-06T09:00:00"])
        data = report.build_monthly(self.vault, "2026-12")
        out = self.root / "export"
        md = report.write_markdown(data, out / "report.md")
        page = report.write_html(data, out / "report.html")
        self.assertTrue(md.is_file())
        self.assertTrue(page.is_file())
        self.assertIn("# NoteFlow 月度复盘", md.read_text(encoding="utf-8"))
        self.assertIn("<!DOCTYPE html>", page.read_text(encoding="utf-8"))
        # 导出目录不是 vault，原笔记仍在
        self.assertTrue(note.is_file())

    def test_cli_refuses_to_write_inside_vault(self) -> None:
        self._write_note("a.md", ['title: "A"', "created: 2026-12-07T09:00:00"])
        inside = self.vault / "report.md"
        code = report.main(
            ["--vault", str(self.vault), "--month", "2026-12", "--markdown", str(inside)]
        )
        self.assertEqual(code, 2)
        self.assertFalse(inside.exists())


if __name__ == "__main__":
    unittest.main()
