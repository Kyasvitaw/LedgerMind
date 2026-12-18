"""The AP exception agent: recalls memory, decides, and ESCALATES when it has no precedent."""
import json, os, re

SYSTEM = """You are an accounts-payable exception agent. Decide how to handle one invoice exception.
Allowed decisions: approve, reject, request_po_amendment, escalate.
Rules:
- You may auto-resolve (approve/reject/request_po_amendment) ONLY if the MEMORY below holds a precedent for the same vendor and same exception type, and the new invoice is consistent with it (for example similar variance %, same cause).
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
                                               messages=msgs, temperature=0.1)
            m = re.search(r"\{.*\}", r.choices[0].message.content or "", re.S)
            out = json.loads(m.group(0))
            if out.get("decision") in {"approve", "reject", "request_po_amendment", "escalate"}:
                return out
        except Exception as e:
            last = e
    return dict(decision="escalate", confidence=0.0, reason=f"LLM error, escalating safely ({last})", cited_memory="")


def _stub_decide(inv, memories):
    """Offline stand-in used only when no GROQ_API_KEY is set (for testing the pipeline)."""
    for m in reversed(memories):
        mt = re.search(r"Decision: (\w+)\.", m)
        if mt:
            return dict(decision=mt.group(1), confidence=0.9, reason="Matched a precedent in memory.", cited_memory=m)
    return dict(decision="escalate", confidence=0.1, reason="No precedent in memory.", cited_memory="")


def decide(inv, memories, inv_text):
    if not memories:  # hard guard: no memory means no autonomy
        return dict(decision="escalate", confidence=0.0, reason="No precedent in memory, so a human must decide.", cited_memory="")
    if os.getenv("GROQ_API_KEY"):
        return _llm_decide(inv_text, memories)
    return _stub_decide(inv, memories)
