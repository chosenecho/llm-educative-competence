"""Authenticated loopback PDF index with page-level checkpoints."""

import base64, hashlib, hmac, json, os, re, sqlite3, threading, time, unicodedata
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(os.environ.get("PDF_INDEX_DATA", "/opt/ka-library-data"))
TOKEN = os.environ.get("PDF_INDEX_TOKEN", "")
LOCK = threading.Lock()
PDF_LOCK = threading.Lock()
RUNNING = set()
PROCESS_LOCK = threading.Lock()
OCR = None
CONVERTERS = None


def variants(text):
    global CONVERTERS
    from opencc import OpenCC
    if CONVERTERS is None:
        CONVERTERS = (OpenCC("t2s"), OpenCC("s2t"))
    text = unicodedata.normalize("NFKC", text).casefold()
    return list(dict.fromkeys([text] + [c.convert(text) for c in CONVERTERS]))


def query_pages(con, document, query):
    if not isinstance(query, str) or len(query) > 256:
        raise ValueError("请传入不超过 256 字符的关键词")
    groups = re.findall(r"[㐀-鿿a-zA-Z0-9]+", unicodedata.normalize("NFKC", query))
    groups = list(dict.fromkeys(groups))
    if not groups:
        raise ValueError("请输入中文或英文关键词")
    if len(groups) > 8 or any(len(g) > 16 for g in groups):
        return dict(query=query, method="fts5-keyword", candidates=[], coverage=[document],
                    guidance="请由模型提炼 1 至 8 个简短关键词，用空格分隔；支持繁简字。不要传入整句问题。")
    forms = [variants(g) for g in groups]
    terms = list(dict.fromkeys(t for vs in forms for v in vs for t in tokens(v)))
    expression = " OR ".join(chr(34) + t + chr(34) for t in terms)
    # Existing indexes remain usable. Filter every match before applying the top-ten limit.
    rows = con.execute(
        "SELECT p.page,p.text,p.method,d.id,d.path,d.version,bm25(search) AS rank FROM search "
        "JOIN pages p ON p.doc=search.doc AND p.page=search.page "
        "JOIN documents d ON d.id=p.doc WHERE search MATCH ? AND p.doc=? ORDER BY rank",
        (expression, document["id"]))
    hits = []
    for r in rows:
        normalized = [re.sub(r"\s+", "", v) for v in variants(r["text"])]
        def contains(v):
            if re.fullmatch(r"[a-z0-9]+", v):
                return re.search(r"(?<![a-z0-9])" + re.escape(v) + r"(?![a-z0-9])",
                                 unicodedata.normalize("NFKC", r["text"]).casefold()) is not None
            return any(v in text for text in normalized)
        if not all(any(contains(v) for v in vs) for vs in forms):
            continue
        original = unicodedata.normalize("NFKC", r["text"]).casefold()
        pos = min((original.find(v) for vs in forms for v in vs if v in original), default=0)
        hits.append(dict(id=r["id"], path=r["path"], version=r["version"],page=r["page"],
                         source=r["method"], snippet=r["text"][max(0,pos-100):pos+450], matchedTerms=groups))
        if len(hits) == 10:
            break
    return dict(query=query, method="fts5-keyword", candidates=hits, coverage=[document],
                matching="all-keyword-groups", guidance="候选页覆盖全部关键词组，仍需看原图确认语义。未命中可减少关键词或换词重试；报告实际查询词、已索引范围和 OCR 漏检风险。即使全书索引完成，也不能仅凭关键词未命中或书的题材断言书中没有相关内容。")


def recognize(image):
    global OCR
    from rapidocr_onnxruntime import RapidOCR

    if OCR is None:
        OCR = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    result, _ = OCR(image)
    return "\n".join(line[1] for line in result or [])


def tokens(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    words = re.findall(r"[a-z0-9]+", text)
    for run in re.findall(r"[㐀-鿿]+", text):
        words.extend(run[i : i + 2] for i in range(len(run) - 1)) if len(
            run
        ) > 1 else words.append(run)
    return words


def database(ns):
    if not re.fullmatch(r"[a-f0-9]{64}", ns):
        raise ValueError("Invalid workspace")
    folder = ROOT / ns
    folder.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(folder / "index.sqlite", timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(
        "CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,path TEXT,version TEXT,total INTEGER DEFAULT 0,status TEXT,error TEXT,updated REAL); CREATE TABLE IF NOT EXISTS pages(doc TEXT,page INTEGER,text TEXT,method TEXT,error TEXT,PRIMARY KEY(doc,page)); CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(doc UNINDEXED,page UNINDEXED,text);"
    )
    return con, folder


def detail(con, doc):
    row = con.execute("SELECT * FROM documents WHERE id=?", (doc,)).fetchone()
    if row is None:
        raise ValueError("未找到文档")
    v = dict(row)
    v["completed"] = con.execute(
        "SELECT count(*) FROM pages WHERE doc=? AND error IS NULL", (doc,)
    ).fetchone()[0]
    v["failedPages"] = [
        dict(r)
        for r in con.execute(
            "SELECT page,error FROM pages WHERE doc=? AND error IS NOT NULL", (doc,)
        )
    ]
    v["imagePages"] = [
        r[0]
        for r in con.execute(
            "SELECT page FROM pages WHERE doc=? AND method IN ('image','ocr') ORDER BY page",
            (doc,),
        )
    ]
    v["textPages"] = con.execute(
        "SELECT count(*) FROM pages WHERE doc=? AND method='text'", (doc,)
    ).fetchone()[0]
    v["ocrPages"] = [
        r[0]
        for r in con.execute(
            "SELECT page FROM pages WHERE doc=? AND method='ocr' ORDER BY page", (doc,)
        )
    ]
    return v


def save_page(con, doc, n, text, method, error=None):
    con.execute(
        "INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?)", (doc, n, text, method, error)
    )
    con.execute("DELETE FROM search WHERE doc=? AND page=?", (doc, n))
    if not error and text:
        con.execute(
            "INSERT INTO search VALUES(?,?,?)", (doc, n, " ".join(tokens(text)))
        )
    con.commit()


def visual_pages(con, folder, doc, pages):
    row = con.execute("SELECT * FROM documents WHERE id=?", (doc,)).fetchone()
    if row is None:
        raise ValueError("未找到文档")
    if (
        not isinstance(pages, list)
        or not pages
        or len(pages) > 4
        or any(type(n) is not int or n < 1 or n > row["total"] for n in pages)
    ):
        raise ValueError("每次最多查看 4 个有效页码")
    import pymupdf

    result = []
    with PDF_LOCK, pymupdf.open(folder / (doc + ".pdf")) as source:
        for n in sorted(set(pages)):
            page = source[n - 1]
            scale = min(2, 1800 / max(page.rect.width, page.rect.height))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            result.append(
                {"page": n, "data": base64.b64encode(pix.tobytes("jpeg")).decode()}
            )
    return {
        "id": doc,
        "path": row["path"],
        "version": row["version"],
        "total": row["total"],
        "pages": result,
        "method": "visual-page-review",
    }


def process(ns, doc):
    with PROCESS_LOCK:
        process_serial(ns, doc)


def process_serial(ns, doc):
    con, folder = database(ns)
    try:
        import pymupdf

        pdf = folder / (doc + ".pdf")
        with PDF_LOCK, pymupdf.open(pdf) as source:
            if source.needs_pass:
                raise ValueError("加密 PDF 需先解密")
            con.execute("UPDATE documents SET total=? WHERE id=?", (len(source), doc))
            con.commit()
            for n, page in enumerate(source, 1):
                old = con.execute(
                    "SELECT error,method FROM pages WHERE doc=? AND page=?", (doc, n)
                ).fetchone()
                if (
                    old is not None
                    and old["error"] is None
                    and old["method"] != "image"
                ):
                    continue
                text = page.get_text(sort=True).strip()
                if text:
                    save_page(con, doc, n, text, "text")
                else:
                    try:
                        scale = min(2, 2000 / max(page.rect.width, page.rect.height))
                        image = page.get_pixmap(
                            matrix=pymupdf.Matrix(scale, scale), alpha=False
                        ).tobytes("png")
                        recognized = recognize(image)
                        save_page(con, doc, n, recognized, "ocr")
                    except Exception as exc:
                        save_page(con, doc, n, "", "image", str(exc))
        v = detail(con, doc)
        status = "partial" if v["failedPages"] else "ready"
        con.execute(
            "UPDATE documents SET status=?,updated=? WHERE id=?",
            (status, time.time(), doc),
        )
        con.commit()
    except Exception as exc:
        con.execute(
            "UPDATE documents SET status='failed',error=?,updated=? WHERE id=?",
            (str(exc), time.time(), doc),
        )
        con.commit()
    finally:
        con.close()
        with LOCK:
            RUNNING.discard((ns, doc))


def dispatch(data):
    ns = data["namespace"]
    con, folder = database(ns)
    try:
        action = data["action"]
        if action == "ingest":
            raw = base64.b64decode(data["data"], validate=True)
            if len(raw) > 64 * 1024 * 1024 or b"%PDF-" not in raw[:1024]:
                raise ValueError("无效 PDF")
            path, version = data["path"], data["version"]
            doc = hashlib.sha256((path + str(version)).encode() + raw).hexdigest()[:32]
            with LOCK:
                old = con.execute(
                    "SELECT status FROM documents WHERE id=?", (doc,)
                ).fetchone()
                legacy = con.execute(
                    "SELECT 1 FROM pages WHERE doc=? AND method='image' LIMIT 1", (doc,)
                ).fetchone()
                if (
                    (ns, doc) in RUNNING
                    or old
                    and old["status"] == "ready"
                    and not legacy
                ):
                    return {"document": detail(con, doc), "reused": True}
                obsolete = []
                for r in con.execute(
                    "SELECT id FROM documents WHERE path=? AND id<>?", (path, doc)
                ).fetchall():
                    if (ns, r["id"]) in RUNNING:
                        raise ValueError("此文件正在入库，请等待完成后重试")
                    obsolete.append(folder / (r["id"] + ".pdf"))
                    con.execute("DELETE FROM search WHERE doc=?", (r["id"],))
                    con.execute("DELETE FROM pages WHERE doc=?", (r["id"],))
                    con.execute("DELETE FROM documents WHERE id=?", (r["id"],))
                (folder / (doc + ".pdf")).write_bytes(raw)
                con.execute(
                    "INSERT INTO documents(id,path,version,status,error,updated) VALUES(?,?,?,'processing',NULL,?) ON CONFLICT(id) DO UPDATE SET status='processing',error=NULL,updated=excluded.updated",
                    (doc, path, version, time.time()),
                )
                con.commit()
                for stale in obsolete:
                    stale.unlink(missing_ok=True)
                RUNNING.add((ns, doc))
                threading.Thread(target=process, args=(ns, doc), daemon=True).start()
            return {"document": detail(con, doc), "reused": False}
        if action == "status":
            return {"document": detail(con, data["id"])}
        if action == "query":
            document = detail(con, data["id"])
            return query_pages(con, document, data.get("query", ""))
        if action == "pages":
            return visual_pages(con, folder, data["id"], data.get("pages", []))
        raise ValueError("未知操作")
    finally:
        con.close()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        status = 200
        try:
            if (
                self.path != "/api"
                or not TOKEN
                or not hmac.compare_digest(
                    self.headers.get("Authorization", ""), "Bearer " + TOKEN
                )
            ):
                status = 403
                raise ValueError("Forbidden")
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 90 * 1024 * 1024:
                status = 413
                raise ValueError("Request too large")
            result = dispatch(json.loads(self.rfile.read(length)))
        except Exception as exc:
            result = {"error": str(exc)}
            status = status if status != 200 else 400
        body = json.dumps(result, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("PDF_INDEX_TOKEN required")
    ROOT.mkdir(parents=True, exist_ok=True)
    for db in ROOT.glob("*/index.sqlite"):
        with sqlite3.connect(db) as con:
            con.execute(
                "UPDATE documents SET status='failed',error='服务重启，重新导入可继续' WHERE status='processing'"
            )
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PDF_INDEX_PORT", "18959"))), Handler).serve_forever()
