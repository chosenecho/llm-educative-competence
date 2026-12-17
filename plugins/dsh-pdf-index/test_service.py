import base64, importlib.util, json, tempfile, time, unittest
from pathlib import Path
import pymupdf

spec = importlib.util.spec_from_file_location(
    "library_service", Path(__file__).with_name("service.py")
)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        s.ROOT = Path(self.temp.name)
        self.ns = "a" * 64

    def tearDown(self):
        self.temp.cleanup()

    def pdf(self, scan=False):
        d = pymupdf.open()
        for text in ["A walk beside the river", "A bridge changes where people meet."]:
            p = d.new_page()
            p.insert_text((50, 80), text)
        if scan:
            raster = pymupdf.open()
            for p in d:
                q = raster.new_page()
                q.insert_image(q.rect, stream=p.get_pixmap().tobytes("png"))
            d = raster
        return base64.b64encode(d.tobytes()).decode()

    def call(self, action, **kw):
        return s.dispatch(dict(namespace=self.ns, action=action, **kw))

    def wait(self, id):
        for _ in range(1000):
            d = self.call("status", id=id)["document"]
            if d["status"] != "processing":
                return d
            time.sleep(0.03)
        self.fail("timeout")

    def test_import_search_reopen_deduplicate(self):
        data = self.pdf()
        r = self.call("ingest", path="book.pdf", version="1", data=data)
        id = r["document"]["id"]
        self.assertEqual(self.wait(id)["status"], "ready")
        hit = self.call("query", query="bridge", id=id)["candidates"][0]
        self.assertEqual(hit["page"], 2)
        self.assertTrue(
            self.call("ingest", path="book.pdf", version="1", data=data)["reused"]
        )
        con, _ = s.database(self.ns)
        self.assertEqual(s.detail(con, id)["completed"], 2)
        con.close()

    def test_scan_pages_are_indexed_without_heavy_ocr(self):
        data = self.pdf(True)
        id = self.call("ingest", path="scan.pdf", version="1", data=data)["document"][
            "id"
        ]
        d = self.wait(id)
        self.assertEqual(d["status"], "ready")
        self.assertEqual(d["completed"], 2)
        self.assertEqual(d["failedPages"], [])
        hits = self.call("query", query="bridge", id=id)["candidates"]
        self.assertEqual(hits[0]["page"], 2)
        self.assertEqual(hits[0]["source"], "ocr")
        self.assertEqual(d["ocrPages"], [1, 2])
        self.assertEqual(d["imagePages"], [1, 2])
        for pages in [[], [0], [3], [True], [1] * 5]:
            with self.assertRaises(ValueError):
                self.call("pages", id=id, pages=pages)
        visual = self.call("pages", id=id, pages=[2])
        self.assertEqual(visual["pages"][0]["page"], 2)
        self.assertTrue(
            base64.b64decode(visual["pages"][0]["data"]).startswith(bytes([255, 216]))
        )

    def test_ocr_failure_retry_and_legacy_upgrade(self):
        from unittest.mock import patch

        data = self.pdf(True)
        with patch.object(s, "recognize", side_effect=RuntimeError("OCR unavailable")):
            id = self.call("ingest", path="retry.pdf", version="1", data=data)[
                "document"
            ]["id"]
            d = self.wait(id)
        self.assertEqual(d["status"], "partial")
        self.assertEqual(len(d["failedPages"]), 2)
        self.assertTrue(self.call("pages", id=id, pages=[1])["pages"])
        con, _ = s.database(self.ns)
        con.execute("UPDATE pages SET error=NULL WHERE doc=?", (id,))
        con.execute("UPDATE documents SET status='ready' WHERE id=?", (id,))
        con.commit()
        con.close()
        self.assertFalse(
            self.call("ingest", path="retry.pdf", version="1", data=data)["reused"]
        )
        self.assertEqual(self.wait(id)["status"], "ready")
        self.assertEqual(
            self.call("query", id=id, query="bridge")["candidates"][0]["page"], 2
        )

    def test_mixed_chinese_ocr_blank_and_text_bypass(self):
        doc = pymupdf.open()
        p = doc.new_page()
        p.insert_text((50, 80), "Native text")
        source = pymupdf.open()
        p = source.new_page()
        p.insert_text(
            (50, 80), "文学与历史改变人们相遇的方式", fontname="china-s", fontsize=20
        )
        p = doc.new_page()
        p.insert_image(p.rect, stream=source[0].get_pixmap().tobytes("png"))
        doc.new_page()
        id = self.call(
            "ingest",
            path="mixed.pdf",
            version="1",
            data=base64.b64encode(doc.tobytes()).decode(),
        )["document"]["id"]
        d = self.wait(id)
        self.assertEqual(d["status"], "ready")
        self.assertEqual(d["textPages"], 1)
        self.assertEqual(d["ocrPages"], [2, 3])
        self.assertEqual(
            self.call("query", id=id, query="历史")["candidates"][0]["page"], 2
        )

    def test_replacement_invalidates_old_index(self):
        data = self.pdf()
        old = self.call("ingest", path="same.pdf", version="1", data=data)["document"][
            "id"
        ]
        self.wait(old)
        new = self.call("ingest", path="same.pdf", version="2", data=data)["document"][
            "id"
        ]
        self.wait(new)
        with self.assertRaises(ValueError):
            self.call("status", id=old)

    def test_encrypted_pdf_reports_failure(self):
        doc = pymupdf.open()
        doc.new_page()
        raw = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret"
        )
        id = self.call(
            "ingest",
            path="encrypted.pdf",
            version="1",
            data=base64.b64encode(raw).decode(),
        )["document"]["id"]
        result = self.wait(id)
        self.assertEqual(result["status"], "failed")
        self.assertIn("加密", result["error"])

    def test_namespace_and_input_validation(self):
        with self.assertRaises(ValueError):
            s.database("../outside")
        with self.assertRaises(ValueError):
            self.call("ingest", path="bad.pdf", version="1", data="YWJj")
        id = self.call("ingest", path="book.pdf", version="1", data=self.pdf())[
            "document"
        ]["id"]
        self.wait(id)
        self.ns = "b" * 64
        for action in ["status", "query", "pages"]:
            with self.assertRaises(ValueError):
                self.call(action, id=id, pages=[1], query="bridge")
        self.assertIn("异化", s.tokens("劳动异化"))

    def test_query_variants_groups_and_unrelated(self):
        con, _ = s.database(self.ns)
        con.execute("INSERT INTO documents VALUES(?,?,?,?,?,?,?)", ("test", "test.pdf", "1", 4, "ready", None, 0))
        for n,text in enumerate(["闰土戴着银项圈", "銀項圈與閏土", "计算是一个词，机器是另一个词", "银项\n圈在脖子上"],1):
            s.save_page(con,"test",n,text,"ocr")
        con.close()
        for term in ["银项圈", "銀項圈"]:
            hits=self.call("query",id="test",query=term)["candidates"]
            self.assertEqual({h["page"] for h in hits},{1,2,4})
        self.assertEqual({h["page"] for h in self.call("query",id="test",query="闰土 银项圈")["candidates"]},{1,2})
        for term in ["量子计算机如何纠正量子比特错误", "计算机", "银项圈 皇帝", "不存在的測試詞彙甲乙丙"]:
            self.assertEqual(self.call("query",id="test",query=term)["candidates"],[])
        self.assertIn("guidance",self.call("query",id="test",query="这个句子真的非常长而且并不是简短关键词所以应当要求提炼关键词"))

    def test_filter_before_limit_and_english_word_boundary(self):
        con, _ = s.database(self.ns)
        con.execute("INSERT INTO documents VALUES(?,?,?,?,?,?,?)", ("test", "test.pdf", "1", 15, "ready", None, 0))
        for page in range(1, 14):
            s.save_page(con, "test", page, "bridgehead bridgehead river", "ocr")
        s.save_page(con, "test", 14, "a bridge crosses the river", "ocr")
        s.save_page(con, "test", 15, "the bridgehead is fortified", "ocr")
        con.close()
        hits = self.call("query", id="test", query="bridge river")["candidates"]
        self.assertEqual([hit["page"] for hit in hits], [14])


if __name__ == "__main__":
    unittest.main()
