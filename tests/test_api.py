"""HTTP tests in a temporary workspace. No network, user files or paid APIs."""
import io
import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import app
from app.paired import analyze
from app.storage import ROOT, initialize


def test_pdf_bytes():
    """A two-page fixture with a unique marker on the second physical page."""
    writer = PdfWriter()
    for phrase in ["Overview of the example", "A violet calibration target marks the Iris camera."]:
        page = writer.add_blank_page(width=600, height=760)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf 40 700 Td ({phrase}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(content)
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, HOLO_DATA=tmp.name, HOLO_CONTAINER="", HOLO_TOKEN="")
        env.start()
        self.addCleanup(env.stop)
        initialize()
        self.c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                   base_url="http://localhost")
        self.addAsyncCleanup(self.c.aclose)

    async def test_static_and_schema(self):
        page = await self.c.get("/")
        self.assertIn("Ask your papers", page.text)
        for path in ["/static/app.js", "/static/mark.svg", "/static/style.css", "/docs"]:
            self.assertEqual((await self.c.get(path)).status_code, 200)
        routes = (await self.c.get("/openapi.json")).json()["paths"]
        for path in ["/ask", "/upload", "/run-experiment", "/results"]:
            self.assertIn(path, routes)

    async def test_pdf_page_dedup_and_removal(self):
        files = {"file": ("paper.pdf", test_pdf_bytes(), "application/pdf")}
        doc = (await self.c.post("/upload", files=files)).json()
        self.assertTrue(doc["created"])
        self.assertEqual(doc["pages"], 2)
        self.assertFalse((await self.c.post("/upload", files=files)).json()["created"])
        query = {"question": "What colour is the calibration target?", "document_id": doc["id"]}
        data = (await self.c.post("/ask", json=query)).json()
        self.assertIn("violet", data["answer"])
        self.assertEqual(data["sources"][0]["page"], 2)
        self.assertEqual(len((await self.c.get("/documents")).json()["items"]), 2)
        self.assertEqual((await self.c.delete("/documents/"+doc["id"])).status_code, 200)
        self.assertEqual((await self.c.post("/ask", json=query)).status_code, 404)
        self.assertEqual((await self.c.delete("/documents/guide")).status_code, 404)

    async def test_text_and_bad_input(self):
        sample = (ROOT / "examples/sample_upload.txt").read_bytes()
        response = await self.c.post("/upload", files={"file": ("sample.txt", sample)})
        self.assertEqual(response.status_code, 200)
        response = await self.c.post("/ask", json={"question": "What colour is the calibration target?"})
        self.assertIn("violet", response.json()["answer"])
        for filename, body in [("blank.txt", b" "), ("script.py", b"print('test')")]:
            response = await self.c.post("/upload", files={"file": (filename, body)})
            self.assertEqual(response.status_code, 400)
        for args in [{"steps":0}, {"seed":-1}, {"budget_kb":1000}, {"wrong": "field"}]:
            self.assertEqual((await self.c.post("/run-experiment", json=args)).status_code, 422)
        self.assertEqual((await self.c.post("/ask", json={"question":"   "})).status_code, 422)

    async def test_run_history_and_exports(self):
        self.assertEqual((await self.c.get("/results")).json(), [])
        run = (await self.c.post("/run-experiment", json={})).json()
        path = "/results/" + str(run["id"])
        self.assertEqual((await self.c.get(path)).json(), run)
        csv = (await self.c.get(path + "/csv")).text
        self.assertEqual(analyze(io.StringIO(csv))["adaptive_outage"], 4/120)
        report = (await self.c.get(path + "/report")).text
        self.assertIn("19.80", report)
        self.assertIn("Synthetic", report)
        q = {"question":"Run an experiment", "settings":{"budget_kb":20}}
        alt = (await self.c.post("/ask", json=q)).json()
        self.assertEqual(alt["run"]["budget_kb"], 20)
        self.assertEqual(len((await self.c.get("/results")).json()), 2)
        self.assertEqual((await self.c.get("/results/3000")).status_code, 404)

    async def test_demo_permissions(self):
        token = "x" * 40
        with patch.dict(os.environ, HOLO_TOKEN=token, HOLO_CONTAINER="1"):
            self.assertEqual((await self.c.get("/health")).status_code, 200)
            for path in ["/", "/docs", "/documents", "/results", "/static/app.js"]:
                self.assertEqual((await self.c.get(path)).status_code, 401)
            auth = ("demo", token)
            self.assertEqual((await self.c.get("/", auth=auth)).status_code, 200)
            upload = await self.c.post("/upload", auth=auth, files={"file": ("d.txt", b"hello")})
            self.assertEqual(upload.status_code, 403)
            q = {"question":"What is an outage?", "local_ai":True}
            self.assertEqual((await self.c.post("/ask", auth=auth, json=q)).status_code, 403)
