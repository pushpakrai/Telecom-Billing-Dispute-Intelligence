"""Opt-in Gemini report generation from allowlisted aggregate numbers."""
import json
import os
import re

import requests


DEFAULT_MODEL = "gemini-3.5-flash-lite"
FINDINGS = ("OK", "OVERBILL", "UNDERBILL", "DUPLICATE", "MISSING_ROUTE",
            "MISSING_CONTRACT", "AMBIGUOUS_CONTRACT", "VOLUME_OUTLIER")


def aggregate(summary):
    return {**{k: int(summary[k]) for k in ("records", "vendors", "total_billed_cents", "potential_recovery_cents")},
            "findings": {k: int(summary["findings"].get(k, 0)) for k in FINDINGS}}


def offline_summary(summary):
    a = aggregate(summary)
    flagged = a["records"] - a["findings"]["OK"]
    return (f"Audit completed across {a['records']:,} lines and {a['vendors']} vendors. "
            f"{flagged:,} lines were flagged for analyst review. "
            f"Potential recovery candidates total ${a['potential_recovery_cents']/100:,.2f}; "
            "this is not confirmed savings. Verify duplicate charge references, effective contract dates "
            "and source invoices before raising any disputes.")


def narrative(summary, *, api_key=None, model=None, post=None):
    api_key = api_key or os.getenv("GEMINI_API_KEY", "")
    model = model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    if not api_key.strip():
        raise ValueError("Configure GEMINI_API_KEY privately to enable Gemini summaries.")
    if not re.fullmatch(r"gemini-[a-z0-9.-]+", model):
        raise ValueError("Invalid GEMINI_MODEL")
    try:
        response = (post or requests.post)(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"systemInstruction": {"parts": [{"text": "Draft a concise finance review of the numeric telecom audit aggregate. "
                  "Money is in USD cents. Never add numerical facts, claim actual savings, or submit disputes. "
                  "Suggest analyst verification and distinguish potential recovery from confirmed recovery."}]},
                  "contents": [{"role": "user", "parts": [{"text": json.dumps(aggregate(summary))}]}],
                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": 800},
                  "safetySettings": [{"category": category, "threshold": "BLOCK_MEDIUM_AND_ABOVE"}
                                     for category in ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH",
                                                      "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")]},
            timeout=(5, 35), allow_redirects=False)
        if not response.ok:
            raise RuntimeError(f"Gemini request failed (HTTP {response.status_code}). Check credentials or quota.")
        data = response.json()
        candidates = data.get("candidates", [])
        if data.get("promptFeedback", {}).get("blockReason") or not candidates or candidates[0].get("finishReason") != "STOP":
            raise RuntimeError("Gemini blocked or did not complete the report.")
        text = "\n".join(p["text"] for p in candidates[0].get("content", {}).get("parts", [])
                         if isinstance(p.get("text"), str) and not p.get("thought"))
        if not text.strip():
            raise RuntimeError("Gemini returned an empty summary.")
        return text[:5000]
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError("Gemini is temporarily unavailable or returned an invalid response.") from None
