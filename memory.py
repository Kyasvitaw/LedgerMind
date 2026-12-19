"""Thin wrapper around Hindsight (retain / recall / reflect) with a local fallback for offline testing."""
import os
from concurrent.futures import ThreadPoolExecutor

BANK = os.getenv("HINDSIGHT_BANK_ID", "ledgermind-demo")
MISSION = ("Accounts-payable exception memory. Remember how each vendor's invoice exceptions were resolved, "
           "who approved them, and why, so future similar exceptions can be handled consistently.")


def describe(inv):
    return (f"Vendor {inv['vendor']}, exception type {inv['exception_type']}, invoice {inv['invoice_no']}, "
            f"invoice ${inv['invoice_amount']:,.2f} vs PO ${inv['po_amount']:,.2f} "
            f"({inv['variance_pct']:+.1f}% variance), cause: {inv['cause']}.")


class Memory:
    def __init__(self):
        self.local = []
        self.ledger = []   # structured precedents: source of truth for numeric reasoning
        self.kw = None
        key = os.getenv("HINDSIGHT_API_KEY")
        url = os.getenv("HINDSIGHT_BASE_URL")
        if key or url:
            self.kw = dict(base_url=url or "https://api.hindsight.vectorize.io", timeout=60.0)
            if key:
                self.kw["api_key"] = key
            try:
                self._call(lambda c: c.create_bank(bank_id=BANK, name="LedgerMind", mission=MISSION))
            except Exception:
                pass  # bank probably exists already

    def _call(self, fn):
        """Run one Hindsight call in a fresh thread with a fresh client, so an interrupted Streamlit run
        can never leave a shared event loop in the 'already running' state."""
        def work():
            from hindsight_client import Hindsight
            with Hindsight(**self.kw) as client:
                return fn(client)
        with ThreadPoolExecutor(max_workers=1) as ex:
            return ex.submit(work).result()

    @property
    def backend(self):
        return "Hindsight" if self.kw else "local (offline test)"

    def precedents(self, inv):
        """Structured (variance, decision) pairs for the same vendor + exception type."""
        return [(p["variance"], p["decision"]) for p in self.ledger
                if p["vendor"] == inv["vendor"] and p["type"] == inv["exception_type"]]

    def recall(self, inv, k=12):
        q = (f"How were {inv['vendor']} {inv['exception_type']} exceptions with "
             f"{inv['variance_pct']:+.1f}% variance resolved before, and who approved them?")
        if self.kw:
            res = self._call(lambda c: c.recall(bank_id=BANK, query=q, budget="mid"))
            return [r.text for r in res.results if inv["vendor"] in r.text][:k]
        key = (inv["vendor"], inv["exception_type"])
        return [t for (v, ty, t) in self.local if (v, ty) == key][-k:]

    def retain(self, inv, outcome):
        text = (f"AP exception resolved. {describe(inv)} Decision: {outcome['decision']}. "
                f"Approved by {outcome['approver']}. Reason: {outcome['reason']}.")
        self.ledger.append(dict(vendor=inv["vendor"], type=inv["exception_type"],
                                variance=abs(inv["variance_pct"]), decision=outcome["decision"]))
        if self.kw:
            self._call(lambda c: c.retain(bank_id=BANK, content=text, context="accounts payable exception resolution"))
        else:
            self.local.append((inv["vendor"], inv["exception_type"], text))
        return text

    def reflect(self, question):
        if self.kw:
            return self._call(lambda c: c.reflect(bank_id=BANK, query=question, budget="low")).text
        return "(reflect needs Hindsight; offline mode stores plain text only)\n" + "\n".join(t for _, _, t in self.local[-8:])