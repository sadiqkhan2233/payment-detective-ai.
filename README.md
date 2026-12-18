# AI Payment Detective

A Streamlit + Groq financial payment control assistant built around deterministic invoice validation.

## What it does

- Maintains an approved invoice ledger and a payment request batch.
- Detects repeated invoice IDs across the complete batch and holds **every copy**.
- Releases only a unique invoice ID with an exact invoice ID, supplier and amount match.
- Holds unknown invoices, supplier mismatches, amount mismatches and missing information.
- Explains every decision with evidence.
- Offers optional Groq-powered natural-language explanations.
- Exports review results to CSV and an Excel audit workbook.

**Safety boundary:** The app recommends RELEASE or HOLD. It never executes or authorizes a payment. A HOLD is a human-review request, not proof of fraud.

## Run locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

The core matching engine works without a Groq key. To enable AI explanations, enter a Groq API key in the sidebar or set `GROQ_API_KEY` as an environment variable / Streamlit secret. Never commit API keys.

For Streamlit Community Cloud, add `GROQ_API_KEY` and optionally `GROQ_MODEL` in App settings → Secrets.

## Deploy to Streamlit Community Cloud

1. Push this repository to GitHub.
2. Sign in to Streamlit Community Cloud and choose **New app**.
3. Select this repository, branch `main`, and `app.py`.
4. Add `GROQ_API_KEY` to app secrets.
5. Deploy.

## Input formats

Approved ledger CSV:
`invoice_id,supplier,approved_amount`

Payment requests CSV:
`payment_id,invoice_id,supplier,amount`

Amounts must be numeric and use the same currency/unit throughout a batch. Supplier names are compared exactly after trimming surrounding whitespace. No fuzzy matching is used for release decisions.

## Decision logic

1. Validate required columns and numeric non-negative amounts.
2. Count invoice IDs across all requests in the batch.
3. Hold all requests whose invoice ID occurs more than once.
4. For unique IDs, require an exact ledger invoice ID, supplier and amount match.
5. Hold all other cases with a specific reason.

## Original workshop example

Expected decisions: P1 HOLD, P2 HOLD, P3 RELEASE, P4 HOLD, P5 HOLD, P6 HOLD.

Expected totals: requested 102,000; recommended release 24,000; hold 78,000.

## Tests

```bash
pytest -q
```

The tests include the original workshop case, repeated-ID handling and the supplier-change challenge.
