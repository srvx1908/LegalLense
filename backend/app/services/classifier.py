"""KanoonGPT-Powered Document Classification Service for LegalLens AI.
Uses the calibrated pipeline trained on the KanoonGPT Indian case-law dataset
augmented with Indian judicial document structures.
"""

from __future__ import annotations
import logging
from pathlib import Path
import re
import joblib

logger = logging.getLogger(__name__)

_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "kanoongpt_classifier.joblib"
_model_pipeline = None

LEGAL_MARKERS = (
    "court", "tribunal", "petitioner", "respondent", "summons", "judgment", "judgement",
    "order", "hon'ble", "writ", "bail", "affidavit", "jurisdiction", "legal notice",
    "advocate", "counsel", "under section", "u/s", "negotiable instruments", "appellant",
    "plaintiff", "defendant", "accused", "complainant", "coram", "case no", "cnr"
)


def get_classifier():
    """Lazily loads the trained KanoonGPT classification pipeline."""
    global _model_pipeline
    if _model_pipeline is not None:
        return _model_pipeline

    if _MODEL_PATH.exists():
        try:
            _model_pipeline = joblib.load(_MODEL_PATH)
            logger.info(f"Loaded KanoonGPT classifier from {_MODEL_PATH}")
            return _model_pipeline
        except Exception as e:
            logger.error(f"Error loading KanoonGPT model from {_MODEL_PATH}: {e}")

    return None


def classify_with_kanoongpt(text: str) -> dict:
    """
    Classifies legal document text using the KanoonGPT trained pipeline
    with ensemble calibration for court docket markers and legal headers.
    """
    model = get_classifier()
    lower = text.lower()

    # Rule-based fallback if model is not loaded
    if model is None:
        from .documents import classify_document_rules
        is_valid, doc_type = classify_document_rules(text)
        return {
            "document_type": doc_type,
            "is_court_document": is_valid,
            "confidence": 0.75 if is_valid else 0.20,
            "low_confidence": False,
            "probabilities": {doc_type: 0.75},
            "top_matches": [{"label": doc_type, "confidence": 0.75}],
            "model_source": "rule_based_fallback",
        }

    try:
        classes = list(model.classes_)
        # Use first 8000 characters for classification
        snippet = text[:8000]
        probs = model.predict_proba([snippet])[0]
        prob_dict = {cls_name: float(prob) for cls_name, prob in zip(classes, probs)}

        # Structural legal heuristics from Indian judicial formats
        # to ensemble with KanoonGPT ML predictions
        weights = {cls_name: 1.0 for cls_name in classes}

        # 1. Non-Court Check
        legal_hits = sum(1 for term in LEGAL_MARKERS if term in lower)
        if legal_hits == 0:
            weights["Non-Court Document"] = 20.0
        elif legal_hits >= 2:
            weights["Non-Court Document"] = 0.01

        # 2. Bail Order
        if any(term in lower for term in ("bail application", "bail granted", "bail is allowed", "bail rejected", "anticipatory bail", "u/s 438", "u/s 439", "cr. misc", "mcrc")):
            weights["Bail Order"] = 15.0

        # 3. Summons
        if "summons to accused" in lower or "summons for settlement" in lower or ("summons" in lower and any(w in lower for w in ("hereby summoned", "attend", "appearance", "answer to a charge"))):
            weights["Court Summons"] = 25.0

        # 4. Legal Notice (Advocate notice)
        if "legal notice" in lower or "statutory notice" in lower or ("notice under section 138" in lower and any(w in lower for w in ("my client", "advocate", "call upon you"))):
            weights["Legal Notice"] = 25.0

        # 5. Court Notice
        elif any(term in lower for term in ("show cause notice", "notice of motion", "notice under article 226", "rule nisi", "court notice")):
            weights["Court Notice"] = 15.0

        # 6. Final Judgment
        if any(term in lower for term in ("\njudgment", "date of judgment", "judgment:", "pronouncement of judgment", "per curiam")) or ("judgment" in lower and any(w in lower for w in ("allowed", "dismissed", "appeal"))):
            weights["Judgment"] = 25.0

        # 7. Petition (Writ Petition, Special Leave Petition, Appeal)
        elif any(term in lower for term in ("writ petition", "special leave petition", "criminal appeal", "civil appeal", "slp(", "cwp", "cwjc", "w.p.", "petition under")):
            weights["Petition"] = 15.0

        # Re-normalize calibrated probabilities
        adjusted = {k: prob_dict.get(k, 0.0) * weights.get(k, 1.0) for k in classes}
        total = sum(adjusted.values()) or 1.0
        normalized_probs = {k: round(v / total, 4) for k, v in adjusted.items()}

        sorted_candidates = sorted(normalized_probs.items(), key=lambda x: x[1], reverse=True)
        best_class, best_prob = sorted_candidates[0]

        is_court_doc = best_class != "Non-Court Document" and legal_hits >= 1

        if not is_court_doc:
            return {
                "document_type": "Non-Court Document",
                "is_court_document": False,
                "confidence": round(float(normalized_probs.get("Non-Court Document", 0.95)), 3),
                "low_confidence": False,
                "probabilities": normalized_probs,
                "top_matches": [{"label": k, "confidence": v} for k, v in sorted_candidates[:3]],
                "model_source": "KanoonGPT-v1 (Indian Case Law Model)",
            }

        # If it was erroneously non-court, pick top legal class
        if best_class == "Non-Court Document":
            best_class, best_prob = sorted_candidates[1]

        low_confidence = best_prob < 0.55

        return {
            "document_type": best_class,
            "is_court_document": True,
            "confidence": round(float(best_prob), 3),
            "low_confidence": low_confidence,
            "probabilities": normalized_probs,
            "top_matches": [{"label": k, "confidence": v} for k, v in sorted_candidates[:3]],
            "model_source": "KanoonGPT-v1 (Indian Case Law Model)",
        }

    except Exception as e:
        logger.error(f"Inference error in KanoonGPT classifier: {e}")
        from .documents import classify_document_rules
        is_valid, doc_type = classify_document_rules(text)
        return {
            "document_type": doc_type,
            "is_court_document": is_valid,
            "confidence": 0.70,
            "low_confidence": True,
            "probabilities": {doc_type: 0.70},
            "top_matches": [{"label": doc_type, "confidence": 0.70}],
            "model_source": "rule_based_fallback",
        }
