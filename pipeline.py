"""One invoice through the full loop: detect -> recall -> decide -> (escalate to human) -> retain."""
from data import ground_truth
from memory import describe


def process(inv, memory, use_memory=True):
    memories = memory.recall(inv) if use_memory else []
    from agent import decide
    out = decide(inv, memories, describe(inv), memory.precedents(inv) if use_memory else None)
    truth = ground_truth(inv)
    auto = out["decision"] != "escalate"
    final = out["decision"] if auto else truth["decision"]           # human resolves escalations
    resolver = "agent" if auto else f"human ({truth['approver']})"
    outcome = dict(decision=truth["decision"], approver=truth["approver"], reason=truth["reason"])  # retain the human-verified decision
    if auto and out["decision"] != truth["decision"]:
        outcome["reason"] += f" (Agent proposed {out['decision']}; corrected by human.)"
    stored = memory.retain(inv, outcome)                              # every resolution becomes memory
    return dict(id=inv["id"], vendor=inv["vendor"], type=inv["exception_type"], variance=inv["variance_pct"],
                agent_decision=out["decision"], final=final, resolver=resolver, auto=auto,
                correct=(final == truth["decision"]), confidence=out.get("confidence"),
                reason=out.get("reason", ""), cited=out.get("cited_memory", ""),
                recalled=memories, stored=stored)