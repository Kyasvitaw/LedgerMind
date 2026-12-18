"""Synthetic AP exception data + the hidden 'senior clerk' policy used to simulate human resolutions."""
import random

VENDORS = {
    "Northwind Logistics": dict(kind="price", lo=2.0, hi=4.5, cause="freight surcharge"),
    "Acme Industrial Supply": dict(kind="price", lo=6.0, hi=9.0, cause="steel price increase"),
    "BrightPath Packaging": dict(kind="missing_po", cause="vendor omitted PO reference"),
    "Helix Office Solutions": dict(kind="duplicate", cause="invoice resubmitted"),
    "Meridian Cloud Services": dict(kind="price", lo=0.2, hi=1.0, cause="FX rounding"),
    "Orion Chemicals": dict(kind="price", lo=1.0, hi=3.0, cause="fuel surcharge"),
}


def ground_truth(inv):
    """What the experienced AP team actually does. The agent must LEARN this from memory."""
    v, t = inv["vendor"], inv["exception_type"]
    if v == "Northwind Logistics":
        return dict(decision="approve", approver="Priya", reason="Freight surcharge within 5% tolerance")
    if v == "Acme Industrial Supply":
        return dict(decision="request_po_amendment", approver="Dan", reason="Steel price increase above 5%: PO must be amended before payment")
    if v == "BrightPath Packaging":
        return dict(decision="approve", approver="Priya", reason="Known vendor, PO matched through order contact, under $5k")
    if v == "Helix Office Solutions":
        return dict(decision="reject", approver="Dan", reason="Duplicate of an already paid invoice")
    if v == "Meridian Cloud Services":
        return dict(decision="approve", approver="Priya", reason="FX rounding under 1%")
    if v == "Orion Chemicals":
        if inv["variance_pct"] < 2.0:
            return dict(decision="approve", approver="Dan", reason="Fuel surcharge under 2%")
        return dict(decision="request_po_amendment", approver="Dan", reason="Fuel surcharge at or above 2% needs PO amendment")
    raise ValueError(v)


def generate_invoices(n=42, seed=7):
    rng = random.Random(seed)
    names = list(VENDORS)
    order = names[:]  # first pass: one of each vendor (cold start), then random repeats
    order += [rng.choice(names) for _ in range(n - len(names))]
    invoices, used_numbers = [], {}
    for i, v in enumerate(order, 1):
        cfg = VENDORS[v]
        po_amount = round(rng.uniform(2000, 4800) if cfg["kind"] == "missing_po" else rng.uniform(3000, 25000), 2)
        inv = dict(id=f"EX-{i:03d}", vendor=v, po_amount=po_amount, invoice_no=f"{v[:3].upper()}-{1000 + i}",
                   po_number=f"PO-{rng.randint(40000, 49999)}", cause=cfg["cause"], variance_pct=0.0)
        if cfg["kind"] == "price":
            pct = round(rng.uniform(cfg["lo"], cfg["hi"]), 1)
            inv["variance_pct"] = pct
            inv["invoice_amount"] = round(po_amount * (1 + pct / 100), 2)
        else:
            inv["invoice_amount"] = po_amount
        if cfg["kind"] == "missing_po":
            inv["po_number"] = None
        if cfg["kind"] == "duplicate":
            earlier = used_numbers.get(v)
            if earlier:
                inv["invoice_no"] = earlier
            else:  # first Helix invoice is a normal-looking one that just needs a look
                inv["invoice_no"] = f"HEL-{1000 + i}"
        used_numbers.setdefault(v, inv["invoice_no"])
        inv["exception_type"] = detect(inv, seen=set(x["invoice_no"] for x in invoices))
        invoices.append(inv)
    # Make Helix's first appearance a true duplicate of a prior paid invoice
    for inv in invoices:
        if inv["vendor"] == "Helix Office Solutions" and inv["exception_type"] != "duplicate":
            inv["exception_type"] = "duplicate"
            inv["cause"] = "invoice resubmitted"
    return invoices


def detect(inv, seen):
    if inv["po_number"] is None:
        return "missing_po"
    if inv["invoice_no"] in seen:
        return "duplicate"
    if abs(inv["invoice_amount"] - inv["po_amount"]) / inv["po_amount"] > 0.001:
        return "price_variance"
    return "other"
