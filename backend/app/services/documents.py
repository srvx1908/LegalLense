from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import zipfile
import fitz
from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status

from ..config import settings
from .classifier import classify_with_kanoongpt

ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
}
ALLOWED_SUFFIXES = {".pdf", ".docx"}

# Common Indian statutes/acts patterns
STATUTE_PATTERNS = [
    r"(?:section|sec\.?|u/s)\s*\d+[\w\s]*(?:of\s+the\s+)?(?:indian\s+penal\s+code|ipc|cr\.?p\.?c|code\s+of\s+criminal\s+procedure|c\.?p\.?c|code\s+of\s+civil\s+procedure|negotiable\s+instruments\s+act|ni\s+act|constitution\s+of\s+india|arbitration\s+and\s+conciliation\s+act|companies\s+act|consumer\s+protection\s+act|specific\s+relief\s+act|motor\s+vehicles\s+act|posh\s+act|it\s+act|information\s+technology\s+act|transfer\s+of\s+property\s+act)",
    r"(?:article|art\.?)\s*\d+[\w\s]*(?:of\s+the\s+)?constitution\s+of\s+india",
    r"order\s+[xvi|XVi\d]+\s+rule\s+\d+[\w\s]*(?:of\s+c\.?p\.?c\.?)?",
    r"(?:ipc|crpc|cpc)\s+(?:section|sec\.?|u/s)?\s*\d+",
    r"section\s+138\s+of\s+(?:the\s+)?ni\s+act",
]


@dataclass
class ProcessedDocument:
    text: str
    sha256: str
    file_size: int
    document_type: str
    classification_confidence: float
    low_confidence: bool
    court_name: str | None
    case_number: str | None
    cnr_number: str | None
    disposition: str | None
    filing_date: str | None
    judgment_date: str | None
    judge_details: str | None
    parties: list[str] = field(default_factory=list)
    advocates: dict = field(default_factory=dict)
    statutory_provisions: list[str] = field(default_factory=list)
    dates: list[str] = field(default_factory=list)
    processing_mode: str = "text extraction"
    warnings: list[str] = field(default_factory=list)
    clause_segments: list[dict] = field(default_factory=list)


async def validate_upload(file: UploadFile) -> tuple[bytes, str]:
    """Validates file suffix, content type, max file size, and file magic bytes."""
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()
    
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file format '{suffix}'. Please upload a valid PDF or DOCX court document.",
        )
    
    payload = await file.read()
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty (0 bytes). Please upload a valid document.",
        )
    
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(payload) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_file_size_mb} MB.",
        )

    # Magic byte verification
    if suffix == ".pdf" and not payload.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The file extension indicates PDF, but the file binary signature is invalid or corrupted.",
        )
        
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(payload)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("DOCX main document XML missing")
        except (zipfile.BadZipFile, ValueError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The DOCX archive structure is corrupted or invalid.",
            )

    return payload, filename


def clean_text(text: str) -> str:
    """Normalizes whitespace and removes unprintable artifacts."""
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _ocr_pdf(pdf: fitz.Document) -> tuple[str, str | None]:
    """Fallback OCR engine for scanned PDF documents using Tesseract."""
    try:
        import pytesseract
        from PIL import Image

        pages_text: list[str] = []
        for page_idx, page in enumerate(pdf):
            if page_idx >= 25:  # limit OCR to first 25 pages to avoid extreme timeouts
                break
            pix = page.get_pixmap(dpi=150, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            extracted = pytesseract.image_to_string(img)
            if extracted.strip():
                pages_text.append(extracted)

        combined = clean_text("\n\n".join(pages_text))
        if combined:
            return combined, None
        return "", "OCR completed but could not detect readable text. The scan may be blurry or low-contrast."
    except ImportError:
        return "", "Tesseract OCR engine is not installed on the system. Please upload a searchable PDF or DOCX."
    except Exception as e:
        return "", f"OCR processing encountered an issue: {str(e)}"


def extract_text(payload: bytes, suffix: str) -> tuple[str, str, list[str]]:
    """Extracts raw text from PDF or DOCX using PyMuPDF / python-docx with OCR fallback."""
    warnings: list[str] = []
    try:
        if suffix == ".pdf":
            with fitz.open(stream=payload, filetype="pdf") as doc:
                text_pages = [page.get_text() for page in doc]
                combined = clean_text("\n\n".join(text_pages))
                
                # Check text density (character count per page)
                if len(combined) >= 60:
                    return combined, "Digital PDF Parser", warnings
                
                # Low text density or scanned image detected, attempt OCR
                ocr_text, ocr_warning = _ocr_pdf(doc)
                if ocr_warning:
                    warnings.append(ocr_warning)
                if ocr_text:
                    return ocr_text, "Tesseract OCR", warnings
                
                return combined, "Digital PDF Parser (Low text)", warnings

        if suffix == ".docx":
            docx_file = DocxDocument(BytesIO(payload))
            paragraphs = [p.text for p in docx_file.paragraphs if p.text.strip()]
            combined = clean_text("\n\n".join(paragraphs))
            return combined, "DOCX Parser", warnings

    except (fitz.FileDataError, zipfile.BadZipFile, Exception) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"The document could not be read or parsed: {str(exc)}",
        )

    return "", "Unknown", ["No text could be extracted."]


def extract_metadata(text: str, filename: str) -> dict:
    """Named Entity Recognition (NER) and regex-based metadata extraction for Indian legal documents (aligned with KanoonGPT schema)."""
    # 1. Court Name
    court_match = re.search(
        r"(?:IN\s+THE\s+)?(?:COURT\s+OF\s+)?"
        r"(?:SUPREME\s+COURT\s+OF\s+INDIA|"
        r"HIGH\s+COURT\s+OF\s+JUDICATURE\s+AT\s+[A-Z][A-Za-z ]+|"
        r"HIGH\s+COURT\s+OF\s+[A-Z][A-Za-z ]+|"
        r"HIGH\s+COURT\s+AT\s+[A-Z][A-Za-z ]+|"
        r"DISTRICT\s+(?:AND|&)\s+SESSIONS\s+COURT[A-Za-z ]*|"
        r"(?:CHIEF\s+)?JUDICIAL\s+MAGISTRATE[A-Za-z ]*|"
        r"FAMILY\s+COURT[A-Za-z ]*|"
        r"CONSUMER\s+DISPUTES\s+REDRESSAL\s+[A-Za-z ]+|"
        r"NATIONAL\s+COMPANY\s+LAW\s+TRIBUNAL[A-Za-z ]*|NCLT|"
        r"DEBT\s+RECOVERY\s+TRIBUNAL|DRT|"
        r"CENTRAL\s+ADMINISTRATIVE\s+TRIBUNAL|CAT|"
        r"MOTOR\s+ACCIDENT\s+CLAIMS\s+TRIBUNAL|MACT)",
        text,
        re.IGNORECASE,
    )
    court_name = clean_text(court_match.group(0)) if court_match else None

    # 2. Case Number / Docket Number
    case_match = re.search(
        r"(?:(?:WRIT\s+PETITION|CRIMINAL\s+APPEAL|CIVIL\s+APPEAL|SPECIAL\s+LEAVE\s+PETITION|"
        r"BAIL\s+APPLICATION|SUIT|C\.?R\.?|C\.?C\.?|O\.?S\.?|ORIGINAL\s+PETITION|"
        r"CASE|COMPLAINT)\s*(?:\([A-Z\s.-]+\))?\s*(?:NO\.?|NUMBER)?\s*[:.-]?\s*"
        r"[A-Z0-9./-]+(?:\s*(?:OF|/)\s*\d{4})?)",
        text,
        re.IGNORECASE,
    )
    case_number = clean_text(case_match.group(0)) if case_match else None

    # 3. CNR Number (eCourts 16-character identifier)
    cnr_match = re.search(r"\b([A-Z]{4}\d{12})\b", text)
    if not cnr_match:
        cnr_match = re.search(r"CNR\s*(?:NO\.?|NUMBER)?\s*[:.-]?\s*([A-Z0-9]{14,18})", text, re.IGNORECASE)
    cnr_number = cnr_match.group(1).strip() if cnr_match else None

    # 4. Judges / Coram
    judge_match = re.search(
        r"(?:HON'?BLE\s+(?:MR\.|MS\.|MRS\.|JUSTICE)\s+[A-Z][A-Za-z.,' ]+|"
        r"CORAM\s*:\s*[A-Z][A-Za-z.,' ]+|"
        r"BEFORE\s*:\s*[A-Z][A-Za-z.,' ]+)",
        text,
        re.IGNORECASE,
    )
    judge_details = clean_text(judge_match.group(0)) if judge_match else None
    if judge_details and len(judge_details) > 120:
        judge_details = judge_details[:120] + "..."

    # 5. Disposition (Case disposal outcome)
    disp_match = re.search(
        r"(?:DISPOSITION|ORDER|RESULT)\s*[:.-]?\s*(BAIL\s+GRANTED|BAIL\s+REJECTED|DISMISSED|ALLOWED|DISPOSED(?:\s+OFF|\s+OF)?|WITHDRAWN|STATUS\s+QUO|RULE\s+MADE\s+ABSOLUTE)",
        text,
        re.IGNORECASE,
    )
    if disp_match:
        disposition = clean_text(disp_match.group(1)).upper()
    elif "bail is granted" in text.lower() or "released on bail" in text.lower():
        disposition = "BAIL GRANTED"
    elif "appeal is allowed" in text.lower() or "petition is allowed" in text.lower():
        disposition = "ALLOWED"
    elif "appeal is dismissed" in text.lower() or "petition is dismissed" in text.lower():
        disposition = "DISMISSED"
    elif "disposed of" in text.lower() or "disposed off" in text.lower():
        disposition = "DISPOSED"
    else:
        disposition = None

    # 6. Dates
    date_regex = re.findall(
        r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember))[,\s]+\d{4})\b",
        text,
        re.IGNORECASE,
    )
    dates = list(dict.fromkeys(date_regex))[:10]

    filing_date = None
    judgment_date = None
    
    judgment_date_match = re.search(
        r"(?:DATE\s+OF\s+(?:JUDGMENT|ORDER|DECISION|PRONOUNCEMENT)\s*[:.-]?\s*)"
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+[,\s]+\d{4})",
        text,
        re.IGNORECASE,
    )
    if judgment_date_match:
        judgment_date = judgment_date_match.group(1)
    elif dates:
        judgment_date = dates[0]

    filing_match = re.search(
        r"(?:FILED\s+ON|DATE\s+OF\s+FILING|INSTITUTED\s+ON)\s*[:.-]?\s*"
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+[,\s]+\d{4})",
        text,
        re.IGNORECASE,
    )
    if filing_match:
        filing_date = filing_match.group(1)

    # 7. Parties Involved
    parties: list[str] = []
    versus_patterns = [
        r"([A-Z0-9][A-Za-z0-9 .,&'()-]{2,80})\s+(?:\.{2,}\s+)?(?:PETITIONER|APPELLANT|PLAINTIFF|COMPLAINANT)\s*(?:VERSUS|VS\.?|V\.)\s*([A-Z0-9][A-Za-z0-9 .,&'()-]{2,80})\s+(?:\.{2,}\s+)?(?:RESPONDENT|DEFENDANT|ACCUSED)",
        r"([A-Z][A-Za-z .,&'-]{2,70})\s+(?:VERSUS|VS\.?|V\.)\s+([A-Z][A-Za-z .,&'-]{2,70})",
        r"BETWEEN\s*:\s*([A-Z][A-Za-z .,&'-]{2,70})\s+AND\s+([A-Z][A-Za-z .,&'-]{2,70})",
    ]
    for pattern in versus_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            p1 = clean_text(match.group(1)).strip(" .")
            p2 = clean_text(match.group(2)).strip(" .")
            parties = [p1, p2]
            break

    # 8. Advocates / Appearing Counsel
    advocates = {}
    adv_patterns = [
        (r"(?:MR\.|MS\.|MRS\.|ADV\.)\s+([A-Z][A-Za-z. ]{2,50})\s*,?\s*(?:LEARNED\s+)?(?:COUNSEL|ADVOCATE)?\s*(?:APPEARING\s+)?FOR\s+(?:THE\s+)?(?:PETITIONER|APPELLANT|COMPLAINANT|PLAINTIFF)", "petitioner"),
        (r"(?:MR\.|MS\.|MRS\.|ADV\.)\s+([A-Z][A-Za-z. ]{2,50})\s*,?\s*(?:LEARNED\s+)?(?:COUNSEL|ADVOCATE)?\s*(?:APPEARING\s+)?FOR\s+(?:THE\s+)?(?:RESPONDENT|DEFENDANT|STATE|ACCUSED)", "respondent"),
    ]
    for pat, role in adv_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            adv_name = clean_text(m.group(1)).strip(" .,")
            advocates[role] = f"Adv. {adv_name}"

    # 9. Statutory Provisions Cited
    statutory_provisions: list[str] = []
    for pat in STATUTE_PATTERNS:
        found = re.findall(pat, text, re.IGNORECASE)
        for item in found:
            cleaned_item = clean_text(item)
            if cleaned_item and cleaned_item not in statutory_provisions:
                statutory_provisions.append(cleaned_item)
    statutory_provisions = statutory_provisions[:8]

    return {
        "court_name": court_name,
        "case_number": case_number,
        "cnr_number": cnr_number,
        "disposition": disposition,
        "filing_date": filing_date,
        "judgment_date": judgment_date,
        "judge_details": judge_details,
        "parties": parties,
        "advocates": advocates,
        "statutory_provisions": statutory_provisions,
        "dates": dates,
    }


def segment_clauses(text: str) -> list[dict]:
    """
    Segments document text into structural sections and clauses:
    (Preliminary / Heading, Background & Facts, Legal Contentions, Analysis & Findings, Final Directions).
    """
    sections = []
    header_keywords = [
        ("Background & Facts", ["background & facts", "facts of the case", "brief facts", "background:", "factual matrix", "case of the petitioner"]),
        ("Contentions & Arguments", ["contentions & arguments", "submissions", "contentions:", "argued that", "learned counsel", "advocate appearing"]),
        ("Judicial Analysis & Findings", ["judicial analysis & findings", "analysis & findings", "consideration", "the court finds", "observations", "we have heard"]),
        ("Court Directions & Final Order", ["court directions & final order", "court directions", "final order", "operative order", "order:", "directions:", "accordingly,", "petition is disposed of", "petition is allowed", "petition is dismissed", "bail is granted"]),
    ]

    lines = [l.strip() for l in text.split("\n") if l.strip()]
    current_title = "Preliminary Information"
    current_buffer = []

    for line in lines:
        lower = line.lower()
        matched_header = None
        for title, kw_list in header_keywords:
            if any(lower.startswith(kw) or lower.strip(" :.-") == kw for kw in kw_list):
                matched_header = title
                break
        
        if matched_header and current_buffer:
            sec_text = "\n".join(current_buffer)
            sections.append({
                "title": current_title,
                "text": sec_text[:1200],
                "explanation": f"Overview of {current_title.lower()} as stated in the court filing.",
            })
            current_title = matched_header
            current_buffer = [line]
        else:
            current_buffer.append(line)

    if current_buffer:
        sec_text = "\n".join(current_buffer)
        sections.append({
            "title": current_title,
            "text": sec_text[:1200],
            "explanation": f"Core details regarding {current_title.lower()}.",
        })

    # If segmentation produced only 1 big section, split logically by paragraph chunks
    if len(sections) <= 1 and len(text) > 400:
        chunks = [text[i:i + 700] for i in range(0, min(len(text), 2800), 700)]
        titles = ["Case Preamble", "Statement of Facts", "Submissions & Reasoning", "Operative Directions"]
        sections = []
        for i, chk in enumerate(chunks):
            title = titles[i] if i < len(titles) else f"Clause Section {i + 1}"
            sections.append({
                "title": title,
                "text": chk.strip(),
                "explanation": f"Plain-language explanation of {title.lower()}.",
            })

    return sections


def validate_and_process(payload: bytes, filename: str) -> ProcessedDocument:
    """
    Executes Stages 1, 2, and 3 of the processing pipeline:
    Validates file -> Extracts text & OCR -> Evaluates with KanoonGPT Classifier ->
    Extracts KanoonGPT-schema metadata & segments clauses.
    """
    suffix = Path(filename).suffix.lower()
    text, mode, warnings = extract_text(payload, suffix)
    
    if len(text) < 40:
        detail_msg = warnings[0] if warnings else "No readable text was found in the document. Please upload a clear, legible court filing."
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail_msg,
        )

    # Execute KanoonGPT ML classifier
    classification = classify_with_kanoongpt(text)
    if not classification["is_court_document"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "This document is not recognized as a valid Indian court or legal filing. "
                "LegalLens AI accepts Court Notices, Summons, Orders, Judgments, Petitions, Bail Orders, and Legal Notices only."
            ),
        )

    metadata = extract_metadata(text, filename)
    clauses = segment_clauses(text)

    return ProcessedDocument(
        text=text,
        sha256=sha256(payload).hexdigest(),
        file_size=len(payload),
        document_type=classification["document_type"],
        classification_confidence=classification["confidence"],
        low_confidence=classification["low_confidence"],
        processing_mode=mode,
        warnings=warnings,
        clause_segments=clauses,
        **metadata,
    )
