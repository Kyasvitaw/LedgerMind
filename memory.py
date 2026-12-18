"""Thin wrapper around Hindsight (retain / recall / reflect) with a local fallback for offline testing."""
import os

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
        self.client = None
        key = os.getenv("HINDSIGHT_API_KEY")
        url = os.getenv("HINDSIGHT_BASE_URL")
        if key or url:
            from hindsight_client import Hindsight
            kw = dict(base_url=url or "https://api.hindsight.vectorize.io", timeout=60.0)
            if key:
                kw["api_key"] = key
            self.client = Hindsight(**kw)
            try:
                self.client.create_bank(bank_id=BANK, name="LedgerMind", mission=MISSION)
            except Exception:
                pass  # bank probably exists already

    @property
    def backend(self):
        return "Hindsight" if self.client else "local (offline test)"

    def recall(self, inv, k=6):
        q = f"How were {inv['vendor']} {inv['exception_type']} exceptions resolved before, and who approved them?"
        if self.client:
            res = self.client.recall(bank_id=BANK, query=q, budget="mid")
            return [r.text for r in res.results][:k]
        key = (inv["vendor"], inv["exception_type"])
        return [t for (v, ty, t) in self.local if (v, ty) == key][-k:]

    def retain(self, inv, outcome):
        text = (f"AP exception resolved. {describe(inv)} Decision: {outcome['decision']}. "
                f"Approved by {outcome['approver']}. Reason: {outcome['reason']}.")
        if self.client:
            self.client.retain(bank_id=BANK, content=text, context="accounts payable exception resolution")
        else:
            self.local.append((inv["vendor"], inv["exception_type"], text))
        return text

    def reflect(self, question):
        if self.client:
            return self.client.reflect(bank_id=BANK, query=question, budget="low").text
        return "(reflect needs Hindsight; offline mode stores plain text only)\n" + "\n".join(t for _, _, t in self.local[-8:])
