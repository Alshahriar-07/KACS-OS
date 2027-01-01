"""Repository-integrity tests for the STEP 01 documentation baseline.

Standard library only. These tests do not validate any OS feature because none
is implemented.
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import validate_repo  # noqa: E402


class RepositoryIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validation = validate_repo.run_validation(ROOT)
        cls.checks = {check["id"]: check for check in cls.validation["checks"]}
        cls.manifest = json.loads(
            (ROOT / "tests" / "fixtures" / "asset_manifest.json").read_text(encoding="utf-8")
        )

    def test_required_context_files_exist(self) -> None:
        for name in validate_repo.REQUIRED_CONTEXT_FILES:
            with self.subTest(file=name):
                path = ROOT / name
                self.assertTrue(path.is_file(), f"missing {name}")
                self.assertGreater(path.stat().st_size, 0, f"empty {name}")

    def test_sixteen_product_decisions_present(self) -> None:
        self.assertEqual(self.checks[2]["errors"], [])
        important = (ROOT / "IMPORTANT_DECISIONS.md").read_text(encoding="utf-8")
        for aid in validate_repo.PRODUCT_ADRS:
            with self.subTest(adr=aid):
                self.assertIn(f"| {aid} |", important)
        decision_log = (
            ROOT / "PROJECT DOCS" / "17_PROJECT_TRACKING" / "DECISION_LOG.md"
        ).read_text(encoding="utf-8")
        for aid in validate_repo.ALL_ADRS:
            with self.subTest(adr=aid):
                self.assertIn(f"## {aid} ", decision_log)

    def test_adr_ids_are_unique_and_sequential(self) -> None:
        self.assertEqual(self.checks[6]["errors"], [])
        log = (
            ROOT / "PROJECT DOCS" / "17_PROJECT_TRACKING" / "DECISION_LOG.md"
        ).read_text(encoding="utf-8")
        headings = [
            line.split(" ")[1]
            for line in log.splitlines()
            if line.startswith("## ADR-")
        ]
        self.assertEqual(headings, list(validate_repo.ALL_ADRS))

    def test_markdown_links_resolve(self) -> None:
        self.assertEqual(self.checks[3]["errors"], [])

    def test_all_assets_exist_and_hashes_match(self) -> None:
        self.assertEqual(self.checks[4]["errors"], [])
        self.assertEqual(self.checks[5]["errors"], [])
        entries = self.manifest["assets"]
        self.assertEqual(len(entries), 10)
        asset_root = ROOT / "Assest"
        on_disk = sorted(
            p.relative_to(ROOT).as_posix()
            for p in asset_root.rglob("*")
            if p.is_file()
        )
        self.assertEqual(sorted(e["path"] for e in entries), on_disk)
        for entry in entries:
            with self.subTest(asset=entry["path"]):
                path = ROOT / entry["path"]
                self.assertTrue(path.is_file())
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(digest, entry["sha256"])
                self.assertEqual(path.stat().st_size, entry["size_bytes"])
                for field in validate_repo.REQUIRED_ASSET_FIELDS:
                    self.assertIn(field, entry)
                    self.assertNotIn(entry[field], (None, ""))

    def test_asset_manifest_document_lists_all_assets(self) -> None:
        manifest_md = (
            ROOT / "PROJECT DOCS" / "04_DESIGN" / "ASSET_MANIFEST.md"
        ).read_text(encoding="utf-8")
        for entry in self.manifest["assets"]:
            with self.subTest(asset=entry["path"]):
                self.assertIn(entry["path"], manifest_md)
                self.assertIn(entry["sha256"], manifest_md)
                self.assertIn(str(entry["size_bytes"]), manifest_md)
                self.assertIn(f"{entry['width']}x{entry['height']}", manifest_md)
        self.assertIn("Assest/", manifest_md)

    def test_asset_directory_spelling_preserved(self) -> None:
        self.assertTrue((ROOT / "Assest").is_dir())
        self.assertFalse((ROOT / "assets").is_dir())

    def test_requirement_ids_complete_and_unique(self) -> None:
        self.assertEqual(self.checks[7]["errors"], [])
        trace = (ROOT / "TRACE.md").read_text(encoding="utf-8")
        for kid in validate_repo.REQUIRED_KOS_IDS:
            with self.subTest(requirement=kid):
                self.assertIn(f"| {kid} |", trace)
        self.assertIn("Legacy requirement ID migration", trace)

    def test_canonical_documents_have_no_editable_duplicates(self) -> None:
        self.assertEqual(self.checks[8]["errors"], [])
        for name in validate_repo.CANONICAL_DUPLICATE_NAMES:
            with self.subTest(document=name):
                self.assertTrue((ROOT / name).is_file())
        pointers = [
            ROOT / "PROJECT DOCS" / "00_PROJECT_CONTEXT" / name
            for name in (
                "PROJECT_BRAIN.md",
                "PROJECT_STATUS.md",
                "IMPORTANT_DECISIONS.md",
                "OPEN_QUESTIONS.md",
                "AI_AGENT_WORK_PROTOCOL.md",
            )
        ]
        pointers.extend(
            [
                ROOT / "PROJECT DOCS" / "17_PROJECT_TRACKING" / "CHANGELOG.md",
                ROOT / "PROJECT DOCS" / "17_PROJECT_TRACKING" / "TRACE.md",
            ]
        )
        for pointer in pointers:
            with self.subTest(pointer=str(pointer.relative_to(ROOT))):
                self.assertTrue(pointer.is_file())
                self.assertIn(
                    validate_repo.POINTER_MARKER,
                    pointer.read_text(encoding="utf-8"),
                )

    def test_missing_or_broken_references(self) -> None:
        self.assertEqual(self.checks[9]["errors"], [])

    def test_validation_has_no_failures(self) -> None:
        self.assertEqual(self.validation["errors"], 0)

    def test_engineering_config_files_exist(self) -> None:
        for name in (".gitignore", ".gitattributes", ".editorconfig"):
            with self.subTest(file=name):
                path = ROOT / name
                self.assertTrue(path.is_file(), f"missing {name}")
                self.assertGreater(path.stat().st_size, 0)

    def test_gitignore_protects_models_secrets_and_images(self) -> None:
        text = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pattern in (
            "ai models/",
            "*.gguf",
            "*.crdownload",
            "*.iso",
            ".env",
            ".freebuff/",
        ):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, text)

    def test_no_unimplemented_application_modules_created(self) -> None:
        # STEP 02 creates os/ (Kali Live Build configuration) and boot/ (GRUB,
        # Plymouth, Syslinux configuration). STEP 03 adds storage/ (KACS
        # storage management subsystem). STEP 04 adds installer/ (graphical
        # installer backend, GTK wizard and ISO integration).
        for implemented_dir in ("os", "boot", "storage", "installer"):
            with self.subTest(directory=implemented_dir):
                path = ROOT / implemented_dir
                self.assertTrue(path.is_dir(), f"missing implemented directory: {implemented_dir}")
                real_files = [p for p in path.rglob("*") if p.is_file()]
                self.assertGreater(len(real_files), 0, f"empty implementation directory: {implemented_dir}")
        for fake_dir in (
            "desktop",
            "services",
            "ai",
            "workspace",
            "apps",
            "catalog",
            "release",
        ):
            with self.subTest(directory=fake_dir):
                self.assertFalse(
                    (ROOT / fake_dir).exists(),
                    f"unexpected application module directory exists before its planned step: {fake_dir}",
                )


if __name__ == "__main__":
    unittest.main()
