"""Comprehensive test suite for LegalLens AI backend services.
Validates authentication, file validation, OCR/text extraction, legal NER classification,
AI risk scoring, ChromaDB embedding indexing, RAG Q&A, and document lifecycle.
"""

import sys
import unittest
from pathlib import Path
import fitz  # PyMuPDF

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import Base, engine


class TestLegalLensBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    def setUp(self):
        # Register a unique user for test isolation
        import uuid
        self.email = f"testuser_{uuid.uuid4().hex[:8]}@example.com"
        self.password = "SecurePassword123!"
        self.name = "Advocate Sharma"
        
        reg_resp = self.client.post("/api/auth/register", json={
            "name": self.name,
            "email": self.email,
            "password": self.password,
        })
        self.assertEqual(reg_resp.status_code, 201)
        self.token = reg_resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def _create_sample_court_pdf(self, title: str, text: str) -> bytes:
        """Creates an in-memory PDF with court styling for testing."""
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 60), title, fontsize=14)
        page.insert_text((50, 100), text, fontsize=10)
        pdf_bytes = doc.write()
        doc.close()
        return pdf_bytes

    def test_01_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["service"], "LegalLens AI Platform")

    def test_02_auth_lifecycle(self):
        # Duplicate registration conflict
        dup_resp = self.client.post("/api/auth/register", json={
            "name": self.name,
            "email": self.email,
            "password": self.password,
        })
        self.assertEqual(dup_resp.status_code, 409)

        # Login success
        login_resp = self.client.post("/api/auth/login", json={
            "email": self.email,
            "password": self.password,
        })
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn("access_token", login_resp.json())

        # Login failure
        bad_login = self.client.post("/api/auth/login", json={
            "email": self.email,
            "password": "WrongPassword!",
        })
        self.assertEqual(bad_login.status_code, 401)

        # Me endpoint
        me_resp = self.client.get("/api/auth/me", headers=self.headers)
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()["email"], self.email.lower())

    def test_03_file_validation_rejections(self):
        # 1. Invalid suffix (txt instead of pdf/docx)
        resp = self.client.post(
            "/api/documents/validate-process",
            files={"file": ("notes.txt", b"plain text content", "text/plain")},
        )
        self.assertEqual(resp.status_code, 415)

        # 2. Corrupted PDF (missing %PDF- magic bytes)
        resp = self.client.post(
            "/api/documents/validate-process",
            files={"file": ("fake.pdf", b"Not a real PDF header", "application/pdf")},
        )
        self.assertEqual(resp.status_code, 422)

        # 3. Non-court document (random essay)
        recipe_pdf = self._create_sample_court_pdf(
            "Chocolate Cake Recipe",
            "Mix 200g flour with sugar and butter. Bake at 180 degrees Celsius for 30 minutes. Serve hot with vanilla ice cream."
        )
        resp = self.client.post(
            "/api/documents/validate-process",
            files={"file": ("recipe.pdf", recipe_pdf, "application/pdf")},
        )
        self.assertEqual(resp.status_code, 422)
        self.assertIn("not recognized as a valid Indian court", resp.json()["detail"])

    def test_04_court_document_processing_and_ner(self):
        court_text = """
        IN THE HIGH COURT OF DELHI AT NEW DELHI
        CRIMINAL APPEAL NO. 452 OF 2024
        
        CORAM: HON'BLE MR. JUSTICE RAJIV SAHAI ENDLAW
        DATE OF JUDGMENT: 14th November 2024
        
        BETWEEN:
        RAMESH KUMAR GUPTA ... PETITIONER
        VERSUS
        STATE OF NCT OF DELHI ... RESPONDENT
        
        JUDGMENT
        
        Facts of the Case:
        The petitioner has preferred this appeal under Section 439 of Cr.P.C. challenging the order passed
        by the learned Sessions Judge in connection with FIR registered under Section 420 and Section 406 of the Indian Penal Code.
        
        Judicial Analysis & Findings:
        We have heard learned counsel for both sides. The prosecution alleges financial discrepancies.
        However, the investigation is complete and charge sheet has already been filed before the Chief Judicial Magistrate.
        No non-bailable warrant is pending.
        
        Court Directions & Final Order:
        Accordingly, the Criminal Appeal is allowed. The petitioner is directed to be released on bail
        upon furnishing a personal bond of Rs. 50,000 with one solvent surety. The petitioner shall appear before
        the trial court on the next date of hearing scheduled for 10/12/2024.
        """
        pdf_bytes = self._create_sample_court_pdf("HIGH COURT OF DELHI", court_text)

        # Pre-flight validation
        val_resp = self.client.post(
            "/api/documents/validate-process",
            files={"file": ("delhi_high_court_appeal.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(val_resp.status_code, 200)
        val_data = val_resp.json()
        self.assertTrue(val_data["valid"])
        self.assertIn("HIGH COURT OF DELHI", val_data["court_name"].upper())
        self.assertIn("CRIMINAL APPEAL NO. 452 OF 2024", val_data["case_number"].upper())
        self.assertEqual(len(val_data["parties"]), 2)
        self.assertIn("RAMESH KUMAR GUPTA", val_data["parties"][0].upper())

        # Full Document Upload with RAG Indexing
        upload_resp = self.client.post(
            "/api/documents",
            headers=self.headers,
            files={"file": ("delhi_high_court_appeal.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(upload_resp.status_code, 201)
        doc_data = upload_resp.json()
        doc_id = doc_data["id"]

        self.assertEqual(doc_data["document_type"], "Judgment")
        self.assertGreaterEqual(doc_data["classification_confidence"], 0.5)
        self.assertIn(doc_data["disposition"], ["ALLOWED", "BAIL GRANTED"])
        self.assertIn("HIGH COURT OF DELHI", doc_data["court_name"].upper())
        self.assertTrue(len(doc_data["clause_breakdown"]) >= 2)
        self.assertIsNotNone(doc_data["summary"])
        self.assertIn(doc_data["risk_level"], ["Low", "Medium", "High"])

        # Duplicate Document Check (409 Conflict)
        dup_resp = self.client.post(
            "/api/documents",
            headers=self.headers,
            files={"file": ("delhi_high_court_appeal.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(dup_resp.status_code, 409)
        self.assertIn("already uploaded", dup_resp.json()["detail"].lower())

        # Fetch Document History
        list_resp = self.client.get("/api/documents", headers=self.headers)
        self.assertEqual(list_resp.status_code, 200)
        self.assertTrue(any(d["id"] == doc_id for d in list_resp.json()))

        # Fetch Specific Document Detail
        detail_resp = self.client.get(f"/api/documents/{doc_id}", headers=self.headers)
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(detail_resp.json()["id"], doc_id)

        # Interactive RAG Question-Answering
        q_resp = self.client.post(
            f"/api/documents/{doc_id}/questions",
            headers=self.headers,
            json={"question": "What is the bail amount ordered by the court?"},
        )
        self.assertEqual(q_resp.status_code, 200)
        q_data = q_resp.json()
        self.assertIn("50,000", q_data["answer"])
        self.assertTrue(len(q_data["sources"]) > 0)

        # Chat history endpoint
        chat_resp = self.client.get(f"/api/documents/{doc_id}/chat", headers=self.headers)
        self.assertEqual(chat_resp.status_code, 200)
        self.assertEqual(len(chat_resp.json()), 1)
        self.assertEqual(chat_resp.json()[0]["query_text"], "What is the bail amount ordered by the court?")

        # Delete document
        del_resp = self.client.delete(f"/api/documents/{doc_id}", headers=self.headers)
        self.assertEqual(del_resp.status_code, 204)

        # Confirm deleted
        get_after = self.client.get(f"/api/documents/{doc_id}", headers=self.headers)
        self.assertEqual(get_after.status_code, 404)

    def test_05_high_risk_summons_detection(self):
        summons_text = """
        IN THE COURT OF CHIEF JUDICIAL MAGISTRATE, PUNE
        SUMMONS TO ACCUSED
        CASE NO. CC/892/2024
        
        BETWEEN:
        M/S FINTECH CAPITAL LTD ... COMPLAINANT
        VERSUS
        SUNIL VERMA ... ACCUSED
        
        UNDER SECTION 138 OF THE NEGOTIABLE INSTRUMENTS ACT
        
        WHEREAS your attendance is necessary to answer to a charge of cheque bounce u/s 138 of NI Act.
        You are hereby strictly summoned to appear in this Court within 7 days of receipt of this notice,
        failing which a non-bailable warrant shall be issued against you and ex-parte proceedings initiated.
        Given under my hand and the seal of the Court, this 20th day of October 2026.
        """
        pdf_bytes = self._create_sample_court_pdf("COURT SUMMONS", summons_text)

        upload_resp = self.client.post(
            "/api/documents",
            headers=self.headers,
            files={"file": ("court_summons_pune.pdf", pdf_bytes, "application/pdf")},
        )
        self.assertEqual(upload_resp.status_code, 201)
        data = upload_resp.json()
        
        self.assertEqual(data["document_type"], "Court Summons")
        self.assertEqual(data["risk_level"], "High")
        self.assertGreaterEqual(data["risk_score"], 60)
        self.assertTrue(any("non-bailable warrant" in rf.lower() for rf in data["risk_factors"]))
        self.assertTrue(any("7-day" in rf.lower() or "7 days" in rf.lower() for rf in data["risk_factors"]))


if __name__ == "__main__":
    unittest.main()
