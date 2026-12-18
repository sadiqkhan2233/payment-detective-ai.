from collections import Counter
import pandas as pd

LEDGER_COLUMNS = ["invoice_id", "supplier", "approved_amount"]
REQUEST_COLUMNS = ["payment_id", "invoice_id", "supplier", "amount"]

def demo_data():
    ledger = pd.DataFrame([
        ["I21", "Atlas", 18000],
        ["I22", "Noor", 24000],
        ["I23", "Atlas", 15000],
        ["I25", "Khyber", 10000],
    ], columns=LEDGER_COLUMNS)
    requests = pd.DataFrame([
        ["P1", "I21", "Atlas", 18000],
        ["P2", "I21", "Atlas", 18000],
        ["P3", "I22", "Noor", 24000],
        ["P4", "I24", "Atlas", 15000],
        ["P5", "I25", "Khyber", 12000],
        ["P6", "I23", "Noor", 15000],
    ], columns=REQUEST_COLUMNS)
    return ledger, requests

def _clean_text(value):
    if pd.isna(value):
        return ""
    return str(value).strip()

def validate_ledger(ledger):
    errors = []
    missing = set(LEDGER_COLUMNS) - set(ledger.columns)
    if missing:
        return [f"Ledger missing columns: {', '.join(sorted(missing))}"]
    if ledger["invoice_id"].map(_clean_text).eq("").any():
        errors.append("Ledger contains a blank invoice ID.")
    ids = ledger["invoice_id"].map(_clean_text)
    if ids.duplicated().any():
        errors.append("Approved ledger contains duplicate invoice IDs; resolve ledger ambiguity before review.")
    amounts = pd.to_numeric(ledger["approved_amount"], errors="coerce")
    if amounts.isna().any() or (amounts < 0).any():
        errors.append("Ledger approved_amount must contain valid non-negative numbers.")
    if ledger["supplier"].map(_clean_text).eq("").any():
        errors.append("Ledger contains a blank supplier.")
    return errors

def validate_requests(requests):
    errors = []
    missing = set(REQUEST_COLUMNS) - set(requests.columns)
    if missing:
        return [f"Requests missing columns: {', '.join(sorted(missing))}"]
    if requests["payment_id"].map(_clean_text).eq("").any():
        errors.append("Requests contain a blank payment ID.")
    amounts = pd.to_numeric(requests["amount"], errors="coerce")
    if amounts.isna().any() or (amounts < 0).any():
        errors.append("Request amount must contain valid non-negative numbers.")
    return errors

def evaluate_payments(ledger, requests):
    ledger_map = {}
    for _, row in ledger.iterrows():
        ledger_map[_clean_text(row["invoice_id"])] = {
            "supplier": _clean_text(row["supplier"]),
            "approved_amount": float(row["approved_amount"])
        }

    ids = requests["invoice_id"].map(_clean_text)
    counts = Counter(x for x in ids if x)
    output = []
    for _, row in requests.iterrows():
        payment_id = _clean_text(row["payment_id"])
        invoice_id = _clean_text(row["invoice_id"])
        supplier = _clean_text(row["supplier"])
        amount = float(row["amount"])
        decision, reason = "HOLD", ""

        if not invoice_id:
            reason = "Missing invoice ID; human verification required."
        elif counts[invoice_id] > 1:
            reason = f"Repeated invoice ID {invoice_id} appears {counts[invoice_id]} times in this batch; hold every copy until verified."
        elif invoice_id not in ledger_map:
            reason = f"Invoice ID {invoice_id} is not present in the approved ledger."
        else:
            approved = ledger_map[invoice_id]
            if supplier != approved["supplier"]:
                reason = f"Supplier mismatch: approved supplier is {approved['supplier']}; request names {supplier or 'blank'}."
            elif amount != approved["approved_amount"]:
                reason = f"Amount mismatch: approved amount is {approved['approved_amount']:,.2f}; requested amount is {amount:,.2f}."
            else:
                decision, reason = "RELEASE", "Exact invoice ID, supplier and amount match; invoice ID is unique in this batch."

        output.append({
            "payment_id": payment_id,
            "invoice_id": invoice_id or "MISSING",
            "supplier": supplier or "MISSING",
            "requested_amount": amount,
            "decision": decision,
            "reason": reason,
        })

    results = pd.DataFrame(output)
    requested_total = float(results["requested_amount"].sum()) if len(results) else 0.0
    release_total = float(results.loc[results.decision == "RELEASE", "requested_amount"].sum()) if len(results) else 0.0
    hold_total = float(results.loc[results.decision == "HOLD", "requested_amount"].sum()) if len(results) else 0.0
    summary = {
        "request_count": int(len(results)),
        "requested_total": requested_total,
        "release_total": release_total,
        "hold_total": hold_total,
        "release_count": int((results.decision == "RELEASE").sum()) if len(results) else 0,
        "hold_count": int((results.decision == "HOLD").sum()) if len(results) else 0,
    }
    return results, summary
