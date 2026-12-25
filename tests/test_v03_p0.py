"""v0.3.0 P0 回归：confidence 语义与 vault 重建的空输入/全失败区分。

运行：
    python -m pytest tests/test_v03_p0.py -q
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import main as cli
from config import Settings
from src import contracts, organizer


def _settings(root: Path) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(root / "vault")
    settings.link_enabled = False
    settings.ensure_dirs()
    return settings


def _markdown(title: str, source: str) -> str:
    return (
        "---\n"
        f'title: "{title}"\n'
        f'source: "{source}"\n'
        'source_type: "image"\n'
        'created: "2026-12-21T10:00:00"\n'
        "course: \"高等数学\"\n"
        "subject: \"数学\"\n"
        "tags: [\"测试\"]\n"
        "---\n\n"
        f"# {title}\n\n"
        "## 要点\n\n"
        f"{title}的正文内容。\n"
    )


class ConfidenceContractTests(unittest.TestCase):
    def test_new_page_defaults_to_explicit_unsupported(self) -> None:
        page = contracts.PageRecord(index=1)
        self.assertEqual(page.confidence, "unsupported")
        self.assertEqual(page.as_dict()["confidence"], "unsupported")

    def test_legacy_null_and_numeric_values_keep_their_meaning(self) -> None:
        legacy_null = contracts.PageRecord.from_dict({"index": 1, "confidence": None})
        self.assertIsNone(legacy_null.confidence)
        numeric = contracts.PageRecord.from_dict({"index": 2, "confidence": 0.9})
        self.assertEqual(numeric.confidence, 0.9)
        unsupported = contracts.PageRecord.from_dict({"index": 3, "confidence": "unsupported"})
        self.assertEqual(unsupported.confidence, "unsupported")

    def test_manifest_without_pages_uses_unsupported_not_null(self) -> None:
        from src import manifest, storage

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sample.png"
            source.write_bytes(b"sample")
            target = manifest.write_manifest(
                root / "output",
                source,
                source_id="sid",
                source_type="image",
                recognition_mode="real",
                pages_total=1,
                pages_ok=1,
                pages_failed=0,
                status="done",
                started_at="2026-12-21T10:00:00",
                vault_dir=str(root / "vault"),
                notes=[str(root / "vault" / "a.md")],
                source_sha256=storage.sha256_file(source),
            )
            data = json.loads(Path(target).read_text(encoding="utf-8"))
        self.assertEqual(data["pages"][0]["confidence"], "unsupported")

    def test_mock_placeholder_is_excluded_from_historical_average(self) -> None:
        from src import report

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = root / "vault"
            manifests = root / "manifests"
            course = vault / "高等数学"
            course.mkdir(parents=True)
            note = course / "a.md"
            note.write_text(
                "---\n"
                'title: "A"\n'
                'created: 2026-12-03T09:00:00\n'
                'course: "高等数学"\n'
                "---\n\n# A\n",
                encoding="utf-8",
            )
            manifest_data = {
                "schema": 2,
                "source_id": "mock",
                "recognition_mode": "mock",
                "started_at": "2026-12-03T09:00:00",
                "finished_at": "2026-12-03T09:01:00",
                "pages_ok": 1,
                "pages": [{"index": 1, "note": str(note), "confidence": 0.5}],
            }
            manifests.mkdir()
            (manifests / "mock.json").write_text(json.dumps(manifest_data), encoding="utf-8")
            data = report.build_monthly(vault, "2026-12", manifest_dir=manifests)
        self.assertIsNone(data["kpi"]["avg_confidence"])
        self.assertEqual(data["kpi"]["confidence_status"], "no_data")


class WorkspacePrivacyTests(unittest.TestCase):
    def test_default_uses_user_directory_without_personal_path(self) -> None:
        import os
        from src import appconfig

        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("NOTEFLOW_WORKSPACE", "NOTEFLOW_PREFERRED_WORKSPACE")
        }
        with mock.patch.dict(os.environ, env, clear=True):
            workspace = appconfig.default_workspace()
        self.assertEqual(workspace, Path.home() / "Documents" / "NoteFlow")
        self.assertNotIn("Trae Work", str(workspace))

        with mock.patch.dict(os.environ, {"NOTEFLOW_WORKSPACE": "~/custom-noteflow"}, clear=False):
            self.assertEqual(appconfig.default_workspace(), Path("~/custom-noteflow").expanduser())

    def test_cleanup_protected_roots_come_from_settings(self) -> None:
        import os
        from src import appconfig, cleanup

        protected = str(Path.home() / "protected-materials")
        with mock.patch.dict(
            os.environ,
            {"NOTEFLOW_CLEANUP_PROTECTED_ROOTS": protected},
            clear=False,
        ):
            env_settings = Settings.from_env()
        self.assertIn(protected, env_settings.cleanup_protected_roots)

        with mock.patch.dict(os.environ, {"NOTEFLOW_WRITE_RETRIES": "9"}, clear=False):
            mapped = appconfig.AppConfig().to_settings()
        self.assertEqual(mapped.write_replace_retries, 9)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = _settings(root)
            settings.cleanup_protected_roots = env_settings.cleanup_protected_roots
            config = mock.Mock()
            service = cleanup.CleanupService(settings, config)
            try:
                self.assertIn(Path(protected), service._deny_roots())
            finally:
                service.release_lock()


class RebuildVaultTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.settings = _settings(self.root)
        self.notes = self.root / "notes"
        self.notes.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _invoke_cli(self) -> tuple[int, str]:
        argv = [
            "main.py",
            "--rebuild-vault",
            "--rebuild-from",
            str(self.notes),
            "--output-dir",
            str(self.settings.output_dir),
            "--vault-dir",
            str(self.settings.vault_dir),
            "--no-links",
            "--log-level",
            "INFO",
        ]
        with mock.patch.object(cli.sys, "argv", argv):
            with self.assertLogs("noteflow", level="INFO") as logs:
                code = cli.main()
        return code, "\n".join(logs.output)

    def test_empty_directory_is_distinct_and_nonzero(self) -> None:
        result = organizer.rebuild_vault(self.notes, self.settings)
        self.assertTrue(result.empty_input)
        self.assertEqual(result.total, 0)
        self.assertEqual(result.updated, 0)

        code, output = self._invoke_cli()
        self.assertEqual(code, 3)
        self.assertIn("未找到可重建的笔记", output)

    def test_missing_directory_still_returns_two(self) -> None:
        self.notes.rmdir()
        argv = [
            "main.py",
            "--rebuild-vault",
            "--rebuild-from",
            str(self.notes),
            "--output-dir",
            str(self.settings.output_dir),
            "--vault-dir",
            str(self.settings.vault_dir),
        ]
        with mock.patch.object(cli.sys, "argv", argv):
            with self.assertLogs("noteflow", level="INFO") as logs:
                code = cli.main()
        self.assertEqual(code, 2)
        self.assertIn("待重建目录不存在", "\n".join(logs.output))

    def test_two_markdown_notes_report_two_of_two(self) -> None:
        (self.notes / "a.md").write_text(_markdown("笔记 A", "a.png"), encoding="utf-8")
        (self.notes / "b.md").write_text(_markdown("笔记 B", "b.png"), encoding="utf-8")

        result = organizer.rebuild_vault(self.notes, self.settings)
        self.assertEqual(result.total, 2)
        self.assertEqual(result.updated, 2)
        self.assertEqual(result.failed, 0)
        self.assertFalse(result.all_failed)
        self.assertEqual(len(result), 2)

    def test_all_failures_are_identifiable_and_cli_returns_one(self) -> None:
        (self.notes / "a.md").write_text(_markdown("笔记 A", "a.png"), encoding="utf-8")
        with mock.patch.object(organizer, "archive_note", side_effect=OSError("模拟归档失败")):
            result = organizer.rebuild_vault(self.notes, self.settings)
        self.assertEqual(result.total, 1)
        self.assertEqual(result.updated, 0)
        self.assertEqual(result.failed, 1)
        self.assertTrue(result.all_failed)

        with mock.patch.object(organizer, "archive_note", side_effect=OSError("模拟归档失败")):
            code, output = self._invoke_cli()
        self.assertEqual(code, 1)
        self.assertIn("重建全部失败：0/1", output)
        self.assertTrue(self.settings.failure_log.is_file())

    def test_one_failure_does_not_block_other_note(self) -> None:
        (self.notes / "a.md").write_text(_markdown("笔记 A", "a.png"), encoding="utf-8")
        (self.notes / "b.md").write_text(_markdown("笔记 B", "b.png"), encoding="utf-8")
        real_archive = organizer.archive_note

        def selective_archive(note, meta, settings, **kwargs):
            if meta.get("source") == "a.png":
                raise OSError("模拟 A 失败")
            return real_archive(note, meta, settings, **kwargs)

        with mock.patch.object(organizer, "archive_note", side_effect=selective_archive):
            result = organizer.rebuild_vault(self.notes, self.settings)
        self.assertEqual(result.total, 2)
        self.assertEqual(result.updated, 1)
        self.assertEqual(result.failed, 1)
        self.assertFalse(result.all_failed)


if __name__ == "__main__":
    unittest.main()
