"""清单 schema 2 测试：旧数据迁移、损坏 JSON、页级记录与 sha256 判重。

运行：
    python -m unittest tests.test_manifest_v2 -v
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src import contracts, manifest, storage


class ManifestV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.output = self.root / "output"
        self.vault = self.root / "vault"
        self.source = self.root / "inbox" / "高等数学.pdf"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"%PDF-fake-content")
        self.source_id = manifest.source_id_for(self.source)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_v1(self, **overrides) -> Path:
        payload = {
            "schema": 1,
            "source_id": self.source_id,
            "source_file": self.source.name,
            "source_size": self.source.stat().st_size,
            "source_mtime_ns": self.source.stat().st_mtime_ns,
            "source_type": "pdf",
            "recognition_mode": "real",
            "pages_total": 2,
            "pages_ok": 2,
            "pages_failed": 0,
            "status": "complete",
            "started_at": "2026-11-20T10:00:00",
            "finished_at": "2026-11-20T10:01:00",
            "vault_dir": str(self.vault),
            "notes": [str(self.vault / "高等数学" / "p1.md"), str(self.vault / "高等数学" / "p2.md")],
            "app_version": "0.1.2",
        }
        payload.update(overrides)
        path = manifest.manifest_path(self.output, self.source_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def test_write_manifest_v2_fields(self) -> None:
        digest = storage.sha256_file(self.source)
        target = manifest.write_manifest(
            self.output,
            self.source,
            source_id=self.source_id,
            source_type="pdf",
            recognition_mode="real",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status=contracts.STATUS_DONE,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.vault),
            notes=[str(self.vault / "高等数学" / "p1.md")],
            source_sha256=digest,
            pages=[contracts.PageRecord(index=1, note=str(self.vault / "a.md"), model="qwen-vl-max")],
        )
        self.assertIsNotNone(target)
        data = json.loads(Path(target).read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], 2)
        self.assertEqual(data["source_sha256"], digest)
        self.assertEqual(data["app_version"], manifest.APP_VERSION)
        self.assertEqual(data["pages"][0]["note"], str(self.vault / "a.md"))
        self.assertEqual(data["pages"][0]["model"], "qwen-vl-max")

    def test_v1_is_migrated_and_rewritten_atomically(self) -> None:
        path = self._write_v1()
        data = manifest.read_manifest(self.output, self.source_id)
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["schema"], 2)
        self.assertEqual(data["status"], contracts.STATUS_DONE)
        self.assertEqual(len(data["pages"]), 2)
        self.assertEqual(data["pages"][0]["index"], 1)
        # 旧数据没有内容摘要，迁移时留空而不是编造
        self.assertEqual(data["source_sha256"], "")

        on_disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema"], 2)

    def test_migration_rewrite_failure_still_reads(self) -> None:
        """重写失败只降级：本次仍按迁移后的内存结果返回。"""
        self._write_v1()
        with mock.patch("src.storage.atomic_write_json", side_effect=OSError("模拟只读目录")):
            data = manifest.read_manifest(self.output, self.source_id)
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["schema"], 2)
        self.assertEqual(data["status"], contracts.STATUS_DONE)

    def test_corrupt_json_returns_none_and_file_untouched(self) -> None:
        path = manifest.manifest_path(self.output, self.source_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{损坏的 json", encoding="utf-8")
        self.assertIsNone(manifest.read_manifest(self.output, self.source_id))
        self.assertEqual(path.read_text(encoding="utf-8"), "{损坏的 json")

    def test_unknown_schema_is_ignored(self) -> None:
        self._write_v1(schema=99)
        self.assertIsNone(manifest.read_manifest(self.output, self.source_id))

    def test_already_done_requires_matching_sha_and_done_status(self) -> None:
        digest = storage.sha256_file(self.source)
        manifest.write_manifest(
            self.output,
            self.source,
            source_id=self.source_id,
            source_type="pdf",
            recognition_mode="real",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status=contracts.STATUS_DONE,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.vault),
            notes=[str(self.vault / "a.md")],
            source_sha256=digest,
        )
        self.assertTrue(manifest.already_done(self.output, self.source))
        self.assertFalse(
            manifest.already_done(self.output, self.source, digest="0" * 64)
        )

    def test_already_done_rejects_partial_or_missing_digest(self) -> None:
        manifest.write_manifest(
            self.output,
            self.source,
            source_id=self.source_id,
            source_type="pdf",
            recognition_mode="real",
            pages_total=2,
            pages_ok=1,
            pages_failed=1,
            status=contracts.STATUS_PARTIAL,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.vault),
            notes=[],
            source_sha256=storage.sha256_file(self.source),
        )
        self.assertFalse(manifest.already_done(self.output, self.source))

    def test_runtime_completion_requires_same_vault_mode_and_existing_notes(self) -> None:
        """T1-2：缺目标库/模式不符/笔记被移走均不能静默跳过。"""
        note = self.vault / "a.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntitle: a ---\n", encoding="utf-8")
        digest = storage.sha256_file(self.source)

        def write(**overrides) -> None:
            values = dict(
                source_id=self.source_id,
                source_type="pdf",
                recognition_mode="real",
                pages_total=1,
                pages_ok=1,
                pages_failed=0,
                status=contracts.STATUS_DONE,
                started_at="2026-12-18T10:00:00",
                vault_dir=str(self.vault),
                notes=[str(note)],
                source_sha256=digest,
            )
            values.update(overrides)
            manifest.write_manifest(self.output, self.source, **values)

        write()
        self.assertTrue(
            manifest.can_skip(
                self.output, self.source, vault_dir=self.vault, recognition_mode="real"
            )
        )
        self.assertEqual(
            manifest.completion_status(
                self.output, self.source, vault_dir=self.vault, recognition_mode="mock"
            )[1],
            "recognition_mode_mismatch",
        )
        self.assertFalse(
            manifest.can_skip(
                self.output, self.source, vault_dir=self.root / "other-vault", recognition_mode="real"
            )
        )
        note.unlink()
        self.assertEqual(
            manifest.completion_status(
                self.output, self.source, vault_dir=self.vault, recognition_mode="real"
            )[1],
            "note_missing",
        )

    def test_runtime_completion_does_not_migrate_legacy_manifest(self) -> None:
        """只读完成判定不得把旧 schema 自动重写；显式 read_manifest 仍可迁移。"""
        path = self._write_v1()
        original = path.read_bytes()
        allowed, reason = manifest.completion_status(
            self.output, self.source, vault_dir=self.vault, recognition_mode="real"
        )
        self.assertFalse(allowed)
        self.assertNotEqual(reason, "missing_manifest")
        self.assertEqual(path.read_bytes(), original)

    def test_contracts_roundtrip(self) -> None:
        page = contracts.PageRecord(index=2, note="b.md", status="ok", confidence=0.9, model="m")
        self.assertEqual(contracts.PageRecord.from_dict(page.as_dict()), page)

        note = contracts.NoteRecord(source_id="abc", path="b.md", page=2, sha256="f" * 64)
        self.assertEqual(contracts.NoteRecord.from_dict(note.as_dict()), note)

        batch = contracts.BatchRecord(
            batch_id="20261218-1",
            started_at="2026-12-18T10:00:00",
            files_total=2,
            files_ok=1,
            skipped=1,
            generation=3,
            notes=[note],
        )
        self.assertEqual(contracts.BatchRecord.from_dict(batch.as_dict()), batch)

        payload = contracts.ManifestV2(
            source_id="abc",
            source_file="a.pdf",
            source_size=1,
            source_mtime_ns=2,
            source_type="pdf",
            recognition_mode="real",
            status=contracts.STATUS_DONE,
            started_at="t0",
            finished_at="t1",
            vault_dir="v",
            notes=["a.md"],
            pages=[page],
            source_sha256="e" * 64,
            pages_total=1,
            pages_ok=1,
            app_version="0.2.0",
        )
        self.assertEqual(contracts.ManifestV2.from_dict(payload.as_dict()), payload)
        self.assertTrue(payload.done)

    def test_noteflow_error_keeps_stage(self) -> None:
        error = contracts.NoteFlowError("归档失败", stage="archive")
        self.assertEqual(str(error), "归档失败")
        self.assertEqual(error.stage, "archive")


if __name__ == "__main__":
    unittest.main()
