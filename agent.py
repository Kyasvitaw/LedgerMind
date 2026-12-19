"""The AP exception agent: recalls memory, decides, and ESCALATES when it has no precedent."""
import json, os, re

SYSTEM = """You are an accounts-payable exception agent. Decide how to handle one invoice exception.
Allowed decisions: approve, reject, request_po_amendment, escalate.
Rules:
- You may auto-resolve (approve/reject/request_po_amendment) ONLY if the MEMORY below holds a precedent for the same vendor and same exception type, and the new invoice is consistent with it (for example similar variance %, same cause).
- Compare the new variance % numerically with each precedent's variance and decision. If precedents with different decisions bracket it, choose escalate.
- If memory is empty, irrelevant, or contradictory for this case, choose escalate. Never guess.
- When you auto-resolve, quote the precedent you relied on in cited_memory.
Reply with ONLY a JSON object: {"decision": "...", "confidence": 0.0-1.0, "reason": "...", "cited_memory": "..."}"""


def _llm_decide(inv_text, memories):
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1")
    mem = "\n".join(f"- {m}" for m in memories) or "(no memories)"
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"NEW EXCEPTION:\n{inv_text}\n\nMEMORY:\n{mem}"}]
    last = None
    for _ in range(3):  # tolerate malformed / failed calls
        try:
            r = client.chat.completions.create(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
                                               messages=msgs, temperature=0.0)
            m = re.search(r"\{.*\}", r.choices[0].message.content or "", re.S)
            out = json.loads(m.group(0))
            if out.get("decision") in {"approve", "reject", "request_po_amendment", "escalate"}:
                return out
        except Exception as e:
            last = e
            if "429" in str(e) or "rate limit" in str(e).lower():
                break  # rate-limited: retrying only burns more of the daily quota
    return dict(decision="escalate", confidence=0.0, reason=f"LLM error, escalating safely ({last})", cited_memory="")


def _stub_decide(inv, memories):
    """Offline stand-in used only when no GROQ_API_KEY is set (for testing the pipeline)."""
    for m in reversed(memories):
        mt = re.search(r"Decision: (\w+)\.", m)
        if mt:
            return dict(decision=mt.group(1), confidence=0.9, reason="Matched a precedent in memory.", cited_memory=m)
    return dict(decision="escalate", confidence=0.1, reason="No precedent in memory.", cited_memory="")


def guard(inv, precedents, margin=0.5):
    """Auto-resolve only when the threshold is not in doubt (monotone-threshold assumption)."""
    if not precedents:
        return False, None, "No structured precedent for this vendor and exception type."
    x = abs(inv["variance_pct"])
    below = [p for p in precedents if p[0] <= x]
    above = [p for p in precedents if p[0] >= x]
    if below and above:                       # interpolation
        vb = max(v for v, _ in below); va = min(v for v, _ in above)
        decs = {d for v, d in below if v == vb} | {d for v, d in above if v == va}
        if len(decs) == 1:
            return True, decs.pop(), f"{x}% is bracketed by precedents at {vb}% and {va}% with the same decision."
        return False, None, f"{x}% lies between precedents with different decisions ({vb}% to {va}%)."
    decs = {d for _, d in precedents}          # extrapolation: only a short, unanimous step
    nearest = min(abs(v - x) for v, _ in precedents)
    if len(decs) == 1 and nearest <= margin:
        return True, next(iter(decs)), f"{x}% is within {margin} pts of a unanimous precedent."
    return False, None, f"{x}% is outside the range seen so far."


def decide(inv, memories, inv_text, precedents=None):
    if not memories and not precedents:  # hard guard: no memory means no autonomy
        return dict(decision="escalate", confidence=0.0, reason="No precedent in memory, so a human must decide.", cited_memory="")
    implied = why = None
    if precedents is not None:
        ok, implied, why = guard(inv, precedents)
        if not ok:
            return dict(decision="escalate", confidence=0.0, reason=why, cited_memory="")
    if os.getenv("GROQ_API_KEY"):
        hint = f"\nPrecedent-implied decision: {implied}." if implied else ""
        out = _llm_decide(inv_text + hint, memories)
        if implied and str(out.get("reason", "")).startswith("LLM error"):   # LLM unavailable: decide from the precedent
            return dict(decision=implied, confidence=0.9, reason=why + " (LLM unavailable; decided from precedent.)", cited_memory=why)
        if implied and out["decision"] not in ("escalate", implied):
            out.update(decision=implied, reason=out.get("reason", "") + " (overridden: contradicted precedent)")
        if out["decision"] != "escalate" and float(out.get("confidence") or 0) < 0.6:
            out.update(decision="escalate", reason="Low confidence, escalating.")
        return out
    if implied:
        return dict(decision=implied, confidence=0.9, reason=why, cited_memory=why)
    return _stub_decide(inv, memories)