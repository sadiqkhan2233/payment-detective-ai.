import os
import io
import json
import pandas as pd
import streamlit as st
from payment_control import evaluate_payments, demo_data, validate_ledger, validate_requests

st.set_page_config(page_title="AI Payment Detective", page_icon="🕵️", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1450px;}
.metric-card {padding: 16px; border: 1px solid rgba(128,128,128,.25); border-radius: 12px;}
.small-muted {color: #7b8491; font-size: .9rem;}
</style>
""", unsafe_allow_html=True)

st.title("🕵️ AI Payment Detective")
st.caption("Financial payment control assistant · Campus Bookshop demonstration")
st.info("Control principle: RELEASE only when invoice ID, supplier and amount match exactly, and the invoice ID occurs once in this batch. HOLD means human review is required; it is not proof of fraud.")

if "ledger" not in st.session_state or "requests" not in st.session_state:
    ledger, requests = demo_data()
    st.session_state.ledger = ledger
    st.session_state.requests = requests

with st.sidebar:
    st.header("Workspace")
    if st.button("Load original workshop example", use_container_width=True):
        st.session_state.ledger, st.session_state.requests = demo_data()
        st.rerun()
    st.divider()
    st.subheader("Groq AI (optional)")
    st.caption("Decision rules work without an API key. Add a key to generate natural-language explanations.")
    groq_key = st.text_input("Groq API key", type="password", value=os.getenv("GROQ_API_KEY", ""))
    model = st.text_input("Groq model", value="openai/gpt-oss-120b")
    st.caption("The AI explains deterministic results; it cannot change RELEASE/HOLD decisions.")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard & review", "📚 Approved ledger", "📥 Payment requests", "🤖 AI review assistant"])

with tab2:
    st.subheader("Approved invoice ledger")
    st.write("Only invoices listed here are eligible for matching.")
    ledger_edit = st.data_editor(st.session_state.ledger, num_rows="dynamic", use_container_width=True, key="ledger_editor")
    if st.button("Save ledger"):
        st.session_state.ledger = ledger_edit
        st.success("Ledger updated for this session.")

with tab3:
    st.subheader("Payment requests")
    st.write("Enter requests directly or upload a CSV with payment_id, invoice_id, supplier, amount.")
    uploaded = st.file_uploader("Upload requests CSV", type=["csv"])
    if uploaded:
        try:
            incoming = pd.read_csv(uploaded)
            required = {"payment_id", "invoice_id", "supplier", "amount"}
            if required.issubset(incoming.columns):
                st.session_state.requests = incoming[list(required)]
                st.success(f"Loaded {len(incoming)} payment requests.")
            else:
                st.error("CSV must contain: payment_id, invoice_id, supplier, amount.")
        except Exception as exc:
            st.error(f"Could not read CSV: {exc}")
    requests_edit = st.data_editor(st.session_state.requests, num_rows="dynamic", use_container_width=True, key="requests_editor")
    if st.button("Save payment requests"):
        st.session_state.requests = requests_edit
        st.success("Payment requests updated for this session.")

try:
    ledger_errors = validate_ledger(st.session_state.ledger)
    request_errors = validate_requests(st.session_state.requests)
    if ledger_errors or request_errors:
        results = pd.DataFrame()
        st.error("Input validation failed. Correct the data before running the review.")
        for err in ledger_errors + request_errors:
            st.write(f"• {err}")
    else:
        results, summary = evaluate_payments(st.session_state.ledger, st.session_state.requests)
        with tab1:
            st.subheader("Payment control dashboard")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Requests", summary["request_count"])
            c2.metric("Recommended release", f"{summary['release_total']:,.2f}")
            c3.metric("On hold", f"{summary['hold_total']:,.2f}")
            c4.metric("Total requested", f"{summary['requested_total']:,.2f}")
            st.caption("Amounts use the same currency/unit supplied in your input.")
            st.subheader("Review queue")
            choice = st.multiselect("Filter decisions", ["RELEASE", "HOLD"], default=["RELEASE", "HOLD"])
            visible = results[results["decision"].isin(choice)]
            st.dataframe(visible, use_container_width=True, hide_index=True)
            st.subheader("Human review required")
            holds = results[results["decision"] == "HOLD"]
            if holds.empty:
                st.success("No exceptions detected in this batch.")
            else:
                for _, row in holds.iterrows():
                    st.warning(f"{row['payment_id']} · {row['invoice_id']}: {row['reason']}")
            st.download_button("Download review report (CSV)", results.to_csv(index=False).encode("utf-8"), "payment_review_report.csv", "text/csv")
            report = io.BytesIO()
            with pd.ExcelWriter(report, engine="openpyxl") as writer:
                results.to_excel(writer, index=False, sheet_name="Review Queue")
                st.session_state.ledger.to_excel(writer, index=False, sheet_name="Approved Ledger")
                st.session_state.requests.to_excel(writer, index=False, sheet_name="Payment Requests")
                pd.DataFrame([summary]).to_excel(writer, index=False, sheet_name="Summary")
            st.download_button("Download audit workbook (Excel)", report.getvalue(), "payment_control_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with tab4:
            st.subheader("AI review assistant")
            st.write("Ask for a plain-language explanation of the current deterministic review. The AI is not the decision engine.")
            question = st.text_area("Your question", "Explain why each held payment needs human review and summarize the release controls.")
            if st.button("Generate AI explanation", type="primary"):
                if not groq_key:
                    st.error("Enter a Groq API key in the sidebar, or set GROQ_API_KEY in your deployment secrets.")
                else:
                    try:
                        from groq import Groq
                        client = Groq(api_key=groq_key)
                        context = {
                            "results": results.to_dict(orient="records"),
                            "summary": summary,
                            "control_policy": "Release only unique invoice IDs with exact invoice ID, supplier and amount match. Every repeated invoice ID copy is HOLD. Unknown invoice, supplier mismatch, amount mismatch or missing data is HOLD. HOLD is not proof of fraud."
                        }
                        response = client.chat.completions.create(
                            model=model,
                            messages=[
                                {"role":"system","content":"You are a cautious financial payment control explainer. Treat supplied results as authoritative. Never alter decisions, authorize payments, infer fraud, or invent facts. Explain evidence and recommend human verification for HOLD cases."},
                                {"role":"user","content":f"Question: {question}\n\nCurrent deterministic results:\n{json.dumps(context, default=str)}"}
                            ],
                            temperature=0.2,
                        )
                        st.markdown(response.choices[0].message.content)
                    except Exception as exc:
                        st.error(f"Groq request failed: {exc}")
except Exception as exc:
    st.error(f"Review could not be completed: {exc}")

st.divider()
st.caption("Prototype for educational demonstration only. No payment is executed or authorized. A human with delegated authority must approve any real payment.")
