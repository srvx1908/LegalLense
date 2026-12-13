import unittest
from uuid import uuid4
import fitz
import httpx

class TestRAGGeminiFlow(unittest.TestCase):
    def setUp(self):
        self.base_url = "http://127.0.0.1:8000"
        self.test_email = f"test_rag_{uuid4().hex[:8]}@legallens.in"
        # Register user
        res = httpx.post(f"{self.base_url}/api/auth/register", json={
            "name": "Gemini RAG Reviewer",
            "email": self.test_email,
            "password": "SecurePassword123!"
        })
        self.assertEqual(res.status_code, 201)
        self.token = res.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def _create_sample_court_pdf(self, title: str, text: str) -> bytes:
        doc = fitz.open()
        page = doc.new_page()
        full_content = f"{title}\n\n{text}"
        page.insert_textbox(fitz.Rect(50, 50, 550, 800), full_content, fontsize=10)
        pdf_bytes = doc.write()
        doc.close()
        return pdf_bytes

    def test_kanoongpt_upload_and_rag_qa_flow(self):
        # 1. Upload court document
        doc_text = """
        IN THE HIGH COURT OF DELHI AT NEW DELHI
        CNR No: DLHC010099882024
        BAIL APPLN. NO. 4501 OF 2024
        
        BETWEEN:
        Rajesh Kumar Petitioner 
        VERSUS 
        State of NCT of Delhi Respondent
        
        CORAM: HON'BLE MR. JUSTICE MANOJ KUMAR OHRI
        Date of Decision: 12th October 2024
        
        Advocate for Petitioner: Mr. Kapil Sibal, Senior Advocate
        Advocate for Respondent: Mr. Sanjay Lao, Standing Counsel
        
        ORDER
        1. The present petition has been filed under Section 439 of the Code of Criminal Procedure, 1973 seeking regular bail.
        2. Learned Senior Counsel for petitioner submits that the applicant has been in judicial custody since 1st June 2024.
        3. Having heard learned counsel, this Court directs that the petitioner be released on bail subject to furnishing a personal bond in the sum of Rs. 1,00,000/- with two solvent sureties of like amount.
        4. The petitioner shall surrender his passport and report to the police station every Monday.
        5. Bail is granted and the petition is disposed of.
        """

        pdf_bytes = self._create_sample_court_pdf("HIGH COURT OF DELHI", doc_text)
        files = {"file": (f"test_court_order_{uuid4().hex[:6]}.pdf", pdf_bytes, "application/pdf")}
        upload_res = httpx.post(f"{self.base_url}/api/documents", headers=self.headers, files=files, timeout=30.0)
        self.assertEqual(upload_res.status_code, 201)
        doc = upload_res.json()

        # Verify KanoonGPT classification and eCourts metadata
        print("\n[Upload Verification]")
        print("  Document Type:", doc["document_type"])
        print("  Confidence:", doc["classification_confidence"])
        print("  CNR Number:", doc["cnr_number"])
        print("  Disposition:", doc["disposition"])
        print("  Advocates:", doc["advocates"])
        self.assertIn(doc["document_type"], ["Bail Order", "Court Order", "Judgment"])
        self.assertGreaterEqual(doc["classification_confidence"], 0.5)
        self.assertEqual(doc["cnr_number"], "DLHC010099882024")
        self.assertIn("BAIL GRANTED", doc["disposition"].upper())

        # 2. Ask question via RAG endpoint without Gemini key (Grounded Context fallback)
        question = "What is the bond amount and surety required for bail?"
        q_res = httpx.post(
            f"{self.base_url}/api/documents/{doc['id']}/questions",
            headers=self.headers,
            json={"question": question},
            timeout=30.0,
        )
        self.assertEqual(q_res.status_code, 200)
        ans_data = q_res.json()
        print("\n[RAG Flow - Fallback Grounded Engine]")
        print("  Engine:", ans_data.get("engine"))
        print("  Answer:", ans_data["answer"])
        print("  Sources Cited:", len(ans_data["sources"]))
        self.assertIn("1,00,000", ans_data["answer"])
        self.assertTrue(len(ans_data["sources"]) > 0)

        # 3. Verify Gemini free-model RAG formatting and answer synthesis (mocked HTTP)
        from unittest.mock import MagicMock, patch
        from backend.app.services.ai import answer_rag_question

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": "The petitioner must surrender his passport and report to the police station every Monday. [Document Reference #1]"
                    }]
                }
            }]
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value.post.return_value = mock_resp

        with patch("httpx.Client", return_value=mock_client):
            gemini_result = answer_rag_question(
                "What are the reporting conditions?",
                ans_data["sources"],
                document_metadata={
                    "court_name": doc["court_name"],
                    "document_type": doc["document_type"],
                    "cnr_number": doc["cnr_number"],
                },
                gemini_api_key="AIzaSyMockedTestKey",
            )

        self.assertIn("Google Gemini", gemini_result["engine"])
        self.assertIn("Monday", gemini_result["answer"])
        self.assertTrue(len(gemini_result["sources"]) > 0)
        called_url = mock_client.__enter__.return_value.post.call_args[0][0]
        self.assertIn("generativelanguage.googleapis.com/v1beta/models/", called_url)
        print("\n[RAG Flow - Gemini Integration Verified]")
        print("  Engine:", gemini_result["engine"])
        print("  Answer:", gemini_result["answer"])

if __name__ == "__main__":
    unittest.main()
