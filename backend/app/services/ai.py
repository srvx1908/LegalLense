"""AI insights and RAG synthesis engine for LegalLens.

Provides domain-specific legal summarization, risk scoring, deadline identification,
required action extraction, and grounded RAG question-answering with verifiable citations.
Supports Google Gemini / Hugging Face if configured, with robust built-in legal heuristics.
"""

from __future__ import annotations
import logging
import os
from pathlib import Path
import re
from ..config import settings

logger = logging.getLogger(__name__)
_ENV_FILE_PATH = Path(__file__).resolve().parents[3] / ".env"


def _load_gemini_credentials() -> tuple[str | None, str]:
    """Reads GEMINI_API_KEY and GEMINI_MODEL from config, env, or project .env file dynamically."""
    api_key = (settings.gemini_api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    model_name = (settings.gemini_model or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()

    if _ENV_FILE_PATH.exists():
        try:
            for raw_line in _ENV_FILE_PATH.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k == "GEMINI_API_KEY" and v:
                    api_key = v
                elif k == "GEMINI_MODEL" and v:
                    model_name = v
        except Exception as e:
            logger.warning(f"Failed reading {_ENV_FILE_PATH}: {e}")

    return (api_key or None), (model_name or "gemini-3.5-flash-lite")


def generate_insights(text: str, document_type: str | None = None) -> dict:
    """
    Performs Stage 4: AI Processing & Risk Assessment.
    Extracts plain-language summary, key facts, court orders, deadlines, required actions,
    and calculates risk score / risk level with explicit risk factors.
    """
    lower = text.lower()
    
    # --- 1. Risk Scoring & Factors Detection ---
    risk_factors: list[str] = []
    risk_score = 15  # baseline low risk

    high_risk_triggers = [
        ("non-bailable warrant", "Non-bailable warrant (NBW) mentioned in document", 45),
        ("bailable warrant", "Bailable warrant issued for non-appearance", 35),
        ("contempt of court", "Contempt of court notice or proceedings", 40),
        ("within 7 days", "Urgent 7-day statutory deadline for response or appearance", 30),
        ("within 24 hours", "Immediate 24-hour compliance requirement", 40),
        ("ex-parte", "Risk of ex-parte adverse proceedings if you fail to appear", 30),
        ("attachment of property", "Attachment or seizure of assets/property warned", 40),
        ("proclaimed offender", "Proclamation under Section 82/83 CrPC", 50),
        ("cognizable", "Involves cognizable penal offences", 25),
        ("interim injunction", "Restraining order or interim injunction granted against party", 30),
    ]

    medium_risk_triggers = [
        ("within 14 days", "14-day timeline to file written statement/reply", 20),
        ("within 30 days", "30-day appeal or reply limitation period", 15),
        ("show cause", "Show-cause notice requiring written explanation", 20),
        ("personal appearance", "Personal appearance before the judge or tribunal directed", 25),
        ("penalty", "Monetary penalty, cost, or fine imposed", 20),
        ("damages", "Claim for legal damages or compensation", 15),
        ("section 138", "Dishonour of cheque under Section 138 NI Act", 25),
    ]

    for phrase, label, weight in high_risk_triggers:
        if phrase in lower:
            risk_factors.append(label)
            risk_score += weight

    for phrase, label, weight in medium_risk_triggers:
        if phrase in lower:
            risk_factors.append(label)
            risk_score += weight

    risk_score = min(max(risk_score, 10), 98)
    if risk_score >= 60:
        risk_level = "High"
    elif risk_score >= 35:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    # --- 2. Actionable Deadlines Extraction ---
    deadlines: list[dict] = []
    
    # Search for date-based and relative deadlines
    deadline_patterns = [
        (r"(?:within|in|before)\s+(\d+\s+(?:days|weeks|hours|months))", "Relative Timeline"),
        (r"(?:next\s+date\s+of\s+hearing|listed\s+for\s+(?:next\s+)?hearing\s+on|matter\s+is\s+listed\s+(?:for\s+hearing\s+)?on|posted\s+to|appear\s+on|hearing\s+on)\s*[:.-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+[,\s]+\d{4})", "Hearing Date"),
        (r"(?:reply|written\s+statement|counter\s+affidavit)\s+(?:to\s+be\s+filed\s+)?(?:within|by|on)\s*([A-Za-z0-9\s,/-]{3,35})", "Filing Deadline"),
    ]

    for pattern, d_type in deadline_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            val = match.group(1).strip()
            if val and len(val) < 60:
                deadlines.append({
                    "date": val,
                    "context": f"{d_type}: '{match.group(0).strip()}'",
                    "urgency": "High" if any(u in val.lower() for u in ("7 days", "24 hours", "tomorrow")) else "Medium",
                })

    # Dedup deadlines
    seen_deadlines = set()
    deduped_deadlines = []
    for d in deadlines:
        if d["date"] not in seen_deadlines:
            seen_deadlines.add(d["date"])
            deduped_deadlines.append(d)
    deadlines = deduped_deadlines[:6]

    # --- 3. Required User Actions ---
    actions: list[str] = []
    if "appear" in lower or "summons" in lower:
        actions.append("Appear before the designated court either in person or through an authorized advocate on the hearing date.")
    if "reply" in lower or "written statement" in lower or "show cause" in lower:
        actions.append("Draft and submit a formal written statement / reply with supporting annexures before the prescribed deadline.")
    if "affidavit" in lower:
        actions.append("Prepare and attest a verified counter-affidavit addressing the allegations raised.")
    if "bail" in lower or "surety" in lower:
        actions.append("Furnish necessary bail bonds and solvent sureties as directed by the court registry.")
    if "vakalatnama" in lower or "counsel" in lower or "advocate" in lower:
        actions.append("Execute a Vakalatnama authorizing legal counsel to represent you in court.")
    if "warrant" in lower:
        actions.append("Urgently contact a criminal defense advocate to move an application for cancellation/recall of warrant.")
    if not actions:
        actions.append("Review the court document with a qualified legal practitioner to ensure timely compliance.")
        actions.append("Preserve the physical certified copy and keep track of upcoming listing dates on the e-Courts portal.")

    # --- 4. Structured Plain-Language Summary ---
    # Optional LLM call if HuggingFace or Gemini configured
    summary_text = _generate_summary_text(text, document_type)

    return {
        "summary": summary_text,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "risk_factors": list(dict.fromkeys(risk_factors))[:5],
        "identified_deadlines": deadlines,
        "required_actions": actions,
    }


def split_legal_sentences(text: str) -> list[str]:
    """Splits legal text into sentences without splitting on abbreviations like Rs., No., Sec., etc."""
    protected = text
    abbreviations = [
        ("Rs.", "__RS_DOT__"),
        ("No.", "__NO_DOT__"),
        ("u/s.", "__US_DOT__"),
        ("Sec.", "__SEC_DOT__"),
        ("Art.", "__ART_DOT__"),
        ("Mr.", "__MR_DOT__"),
        ("Mrs.", "__MRS_DOT__"),
        ("Ms.", "__MS_DOT__"),
        ("Dr.", "__DR_DOT__"),
        ("Hon'ble", "__HONBLE__"),
        ("vs.", "__VS_DOT__"),
        ("v.", "__V_DOT__"),
        ("Co.", "__CO_DOT__"),
        ("Ltd.", "__LTD_DOT__"),
        ("Pvt.", "__PVT_DOT__"),
    ]
    for abbr, token in abbreviations:
        protected = re.sub(re.escape(abbr), token, protected, flags=re.I)

    parts = re.split(r"(?<=[.!?])\s+", protected)
    results = []
    for part in parts:
        restored = part
        for abbr, token in abbreviations:
            restored = restored.replace(token, abbr)
        if restored.strip():
            results.append(restored.strip())
    return results


def _generate_summary_text(text: str, document_type: str | None) -> str:
    """Generates a structured, plain-language legal summary."""
    hf_model = settings.huggingface_summarizer_model
    if hf_model:
        try:
            from transformers import pipeline
            summarizer = pipeline("summarization", model=hf_model)
            res = summarizer(text[:10000], max_length=220, min_length=60, do_sample=False)
            return res[0]["summary_text"]
        except Exception as e:
            logger.warning(f"HF Summarizer failed ({e}), falling back to heuristic summarizer.")

    # Intelligent legal extraction summary
    sentences = split_legal_sentences(text)
    cleaned_sentences = [s.strip() for s in sentences if len(s.strip()) > 35]

    overview = (
        f"This document is an Indian {document_type or 'court filing'}. "
        "It sets out formal judicial proceedings, claims, and instructions between the involved parties."
    )
    
    key_points = []
    for s in cleaned_sentences:
        lower_s = s.lower()
        if any(kw in lower_s for kw in ("directed", "ordered", "petition is", "held that", "summons to appear", "bail is", "hereby required")):
            if len(s) < 300 and s not in key_points:
                key_points.append(s)
        if len(key_points) >= 3:
            break

    if not key_points and len(cleaned_sentences) >= 2:
        key_points = cleaned_sentences[:3]

    summary_body = " ".join(key_points)
    return f"{overview} {summary_body}".strip()


def answer_rag_question(
    question: str,
    chunks: list[dict],
    document_metadata: dict | None = None,
    gemini_api_key: str | None = None,
) -> dict:
    """
    RAG synthesis: Answers user questions strictly grounded in retrieved chunks,
    providing plain-language explanations with clause citations.
    Uses Google Gemini (gemini-1.5-flash) when key is available, with grounded fallback.
    """
    if not chunks:
        return {
            "answer": (
                "I could not find relevant content regarding your question in this uploaded document. "
                "Please verify if the topic is covered in this filing or consult your advocate."
            ),
            "sources": [],
            "engine": "no_context",
        }

    # Load Gemini API key & model dynamically from .env / environment
    env_key, configured_model = _load_gemini_credentials()
    active_key = (gemini_api_key or env_key or "").strip()

    if active_key:
        try:
            answer, used_model = _call_gemini_rag(
                question, chunks, document_metadata, active_key, preferred_model=configured_model
            )
            return {
                "answer": answer,
                "sources": chunks,
                "engine": f"Google Gemini ({used_model})",
            }
        except Exception as e:
            logger.warning(f"Gemini RAG API call failed ({e}), falling back to grounded context synthesizer.")

    # Heuristic grounded RAG engine
    q_words = set(re.findall(r"\w{3,}", question.lower()))

    # Find sentences most relevant to user's question
    scored_sentences: list[tuple[float, str, int]] = []
    for chunk_idx, c in enumerate(chunks):
        c_text = c["text"]
        for sent in split_legal_sentences(c_text):
            sent = sent.strip()
            if len(sent) < 20:
                continue
            s_words = set(re.findall(r"\w{3,}", sent.lower()))
            overlap = len(q_words & s_words)
            if overlap > 0:
                scored_sentences.append((overlap, sent, chunk_idx + 1))

    scored_sentences.sort(key=lambda x: x[0], reverse=True)

    if scored_sentences:
        top_sentences = scored_sentences[:3]
        synthesis_lines = [s[1] for s in top_sentences]
        citations = [f"[Document Reference #{s[2]}]" for s in top_sentences]
        
        answer_text = (
            f"Based on the uploaded document:\n\n"
            f"{' '.join(synthesis_lines)}\n\n"
            f"Citation: {', '.join(sorted(set(citations)))}."
        )
    else:
        # Fall back to presenting the top relevant chunk
        top_chunk = chunks[0]["text"]
        answer_text = (
            f"Based on the relevant section of your document:\n\n"
            f"\"{top_chunk[:450]}...\"\n\n"
            f"[Document Reference #1]"
        )

    return {
        "answer": answer_text,
        "sources": chunks,
        "engine": "Grounded Context Engine (Offline / RAG)",
    }


def _call_gemini_rag(
    question: str,
    chunks: list[dict],
    document_metadata: dict | None,
    api_key: str,
    preferred_model: str = "gemini-3.5-flash-lite",
) -> tuple[str, str]:
    """Invokes Google Gemini free model with strict context grounding and model fallback."""
    import httpx

    meta_parts = []
    if document_metadata:
        if document_metadata.get("court_name"):
            meta_parts.append(f"Court: {document_metadata['court_name']}")
        if document_metadata.get("document_type"):
            meta_parts.append(f"Document Type: {document_metadata['document_type']}")
        if document_metadata.get("case_number"):
            meta_parts.append(f"Case No: {document_metadata['case_number']}")
        if document_metadata.get("cnr_number"):
            meta_parts.append(f"CNR: {document_metadata['cnr_number']}")
        if document_metadata.get("disposition"):
            meta_parts.append(f"Outcome/Disposition: {document_metadata['disposition']}")

    meta_header = " | ".join(meta_parts) if meta_parts else "Indian Court Document"
    context = "\n\n---\n\n".join([f"[Document Reference #{c.get('chunk_index', idx) + 1}]:\n{c['text']}" for idx, c in enumerate(chunks)])

    prompt = f"""You are LegalLens AI, an assistive legal explainer for Indian citizens.
You are given verified excerpts from an Indian legal filing.

{meta_header}

Document Excerpts:
{context}

User Question: {question}

Instructions:
1. Answer the question in simple, everyday English without using dense legalese.
2. Strictly ground your response in the excerpts provided above. Do NOT make up facts or legal provisions.
3. Include specific citations to the excerpts you relied on (e.g., [Document Reference #1]).
4. If the excerpts do not contain the answer, explicitly say: "This document does not contain information regarding this question. Please consult an advocate for guidance."
5. Clearly highlight any deadlines, monetary sums, or required court appearances.

Answer:"""

    candidate_models = list(dict.fromkeys([
        preferred_model,
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-flash-latest",
        "gemini-2.5-flash",
    ]))

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 800,
            "topP": 0.95,
        },
    }

    last_error: Exception | None = None
    with httpx.Client(timeout=20.0) as client:
        for model_name in candidate_models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            resp = client.post(url, json=payload)
            if resp.status_code == 404:
                last_error = RuntimeError(f"Gemini model '{model_name}' not found (404)")
                continue
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text, model_name

    raise last_error or RuntimeError("No Gemini free model endpoint succeeded.")
