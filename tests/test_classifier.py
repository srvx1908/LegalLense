import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.services.classifier import classify_with_kanoongpt

samples = [
    ("Judgment", "IN THE HIGH COURT OF DELHI. CRIMINAL APPEAL NO. 452 OF 2024. DATE OF JUDGMENT: 14th Nov. JUDGMENT: Appeal is allowed."),
    ("Bail Order", "IN THE HIGH COURT AT PATNA. CR. MISC./1505/2020. APPLICATION FOR BAIL U/S 439 CrPC. Disposition: BAIL GRANTED."),
    ("Court Summons", "IN THE COURT OF CJM PUNE. SUMMONS TO ACCUSED UNDER SECTION 138 OF NI ACT. You are hereby summoned to appear on 10/12/2026."),
    ("Petition", "IN THE HIGH COURT OF BOMBAY. WRIT PETITION (CIVIL) NO. 3089 OF 2026. UNDER ARTICLE 226 OF CONSTITUTION. PRAYER FOR WRIT."),
    ("Court Notice", "IN THE HIGH COURT OF DELHI. SHOW CAUSE NOTICE UNDER ARTICLE 226. You are required to show cause within 14 days."),
    ("Legal Notice", "LEGAL NOTICE FROM ADVOCATE. Under instructions from my client, notice under Section 138 of NI Act."),
    ("Non-Court", "Mix 2 cups flour, sugar and butter. Bake delicious chocolate cookies at 180 degrees Celsius."),
]

print("\n" + "=" * 65)
print("KanoonGPT AI Document Classifier Evaluation")
print("=" * 65)
for expected, txt in samples:
    r = classify_with_kanoongpt(txt)
    status = "PASS" if (expected == r["document_type"] or (expected == "Non-Court" and not r["is_court_document"])) else "CHECK"
    print(f"[{status}] Expected: {expected:15} | Predicted: {r['document_type']:18} | Conf: {r['confidence']:.2f} | Valid: {r['is_court_document']}")
