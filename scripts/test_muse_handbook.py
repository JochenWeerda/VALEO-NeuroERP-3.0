import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from muse_handbook import supplement


class HandbookTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.batch = self.root / "batch" / "part"
        (self.batch / "img").mkdir(parents=True)
        (self.root / "img").mkdir()
        self.chapter = self.root / "pos.md"
        self.section = "### Klärfälle\n\n**Route:** `/pos/klaerfaelle` · **Modul:** `pos`\n\n**Schritte:**\n"
        self.chapter.write_text(self.section, encoding="utf-8")
        self.item = dict(path="pos/klaerfaelle", slug="pos__klaerfaelle", status="ok",
                         approval="approved", imageQc={"ok": True})
        self.image = self.root / "img/pos__klaerfaelle.webp"
        self.source = self.batch / "img" / self.image.name
        Image.new("RGB", (32, 24)).save(self.source, "WEBP")
        (self.root / "screenshot-manifest.json").write_text('{"entries":[]}', encoding="utf-8")

    def apply_batch(self):
        (self.batch / "screenshot-manifest.json").write_text(json.dumps({"entries": [self.item]}), encoding="utf-8")
        return supplement(self.root, self.batch.parent)

    def test_insert_once(self):
        self.assertEqual(self.apply_batch(), 1)
        self.assertEqual(self.apply_batch(), 0)
        self.assertIn("(img/pos__klaerfaelle.webp)\n\n**Schritte:**", self.chapter.read_text(encoding="utf-8"))

    def test_truncated_webp(self):
        self.source.write_bytes(self.source.read_bytes()[:16])
        with self.assertRaisesRegex(ValueError, "WebP"):
            self.apply_batch()
        self.assertFalse(self.image.exists())

    def test_invalid_existing(self):
        self.apply_batch()
        self.chapter.write_text(self.section, encoding="utf-8")
        self.image.write_bytes(b"RIFF1234WEBPtest")
        self.assertEqual(self.apply_batch(), 0)

    def test_failed_qc_existing(self):
        self.apply_batch()
        self.chapter.write_text(self.section, encoding="utf-8")
        self.item["imageQc"]["ok"] = False
        (self.root / "screenshot-manifest.json").write_text(json.dumps({"entries": [self.item]}), encoding="utf-8")
        self.assertEqual(self.apply_batch(), 0)

    def test_pending(self):
        self.item["approval"] = "pending"
        self.assertEqual(self.apply_batch(), 0)
        self.assertFalse(self.image.exists())

    def test_existing(self):
        self.image.write_bytes(b"original")
        self.assertEqual(self.apply_batch(), 0)
        self.assertEqual(self.image.read_bytes(), b"original")

    def test_other_image(self):
        self.chapter.write_text(self.section + "![Beispiel](img/alt.webp)", encoding="utf-8")
        self.assertEqual(self.apply_batch(), 0)

    def test_mismatch(self):
        self.item["path"] = "finance/rechnungstapel"
        with self.assertRaises(ValueError):
            self.apply_batch()


if __name__ == "__main__":
    unittest.main()
