"""Optional Claude narrative using only numeric aggregate findings."""
import os
import json
import requests


def narrative(summary, *, api_key=None, model=None, post=requests.post):
    api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
    model = model or os.getenv("ANTHROPIC_MODEL")
    if not api_key or not model:
        raise ValueError("Set ANTHROPIC_API_KEY and ANTHROPIC_MODEL; the CLI never calls Claude by default.")
    # Avoid vendor identifiers, raw invoices, contracts, and free-text data.
    aggregate = {key: summary[key] for key in ("records","vendors","findings","total_billed_cents","potential_recovery_cents")}
    r = post("https://api.anthropic.com/v1/messages",
             headers={"x-api-key":api_key,"anthropic-version":"2023-06-01","content-type":"application/json"},
             json={"model":model,"max_tokens":500,
                   "system":"Draft a concise finance review summary of aggregate telecom audit findings. Amounts are USD cents. Do not claim confirmed savings or add new numerical facts. Recommend human verification of potential disputes. The dataset may be synthetic.",
                   "messages":[{"role":"user","content":json.dumps(aggregate)}]},timeout=(5,30))
    if not r.ok:
        raise RuntimeError(f"Claude request failed with HTTP {r.status_code}")
    data = r.json()
    text = "\n".join(x["text"] for x in data.get("content",[]) if x.get("type")=="text" and isinstance(x.get("text"),str))
    if not text: raise RuntimeError("Claude returned no text")
    return text[:5000]
