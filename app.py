# Demo screen: streamlit run app.py
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from docrecon.advice import LABEL as ANSWER  # noqa: E402
from docrecon.advice import advice  # noqa: E402
from docrecon.export import orders_csv  # noqa: E402
from docrecon.match import read_payments  # noqa: E402
from docrecon.pipeline import Pipeline, feedback  # noqa: E402
from docrecon.readers import READERS, create_reader, default_reader  # noqa: E402
from docrecon.sources import FileSource, MailboxSource, from_bytes  # noqa: E402
from docrecon.store import Store  # noqa: E402

HERE = Path(__file__).parent
LABEL = {"auto_match": ":green[Matched automatically]", "review": ":orange[Needs a person]", "reject": ":red[Rejected]"}

st.set_page_config("Signed-document reconciliation", layout="wide")
store = Store(str(HERE / "docrecon.sqlite"))

with st.sidebar:
    st.header("Input")
    engine = st.radio("Reader", list(READERS), index=list(READERS).index(default_reader()),
                      captions=["Claude API, needs a key", "Gemini API, needs a key", "Your own Claude Code login", "Regex baseline"])
    uploaded_payments = st.file_uploader("Payments (CSV)", type="csv")
    payments_text = uploaded_payments.getvalue().decode() if uploaded_payments else (HERE / "samples/payments.csv").read_text()
    st.caption("Using your payments file" if uploaded_payments else "Using samples/payments.csv")
    files = st.file_uploader("Signed PDFs or emails", type=["pdf", "eml"], accept_multiple_files=True)
    docs = []
    if st.button("Process uploads", type="primary", disabled=not files, width="stretch"):
        docs = [d for f in files for d in from_bytes(f.name, f.getvalue())]
    if st.button("Load the sample inbox", width="stretch"):
        docs = FileSource(HERE / "samples").fetch()
    if st.button("Fetch from mailbox", width="stretch", help="Reads PDFs from unread emails. Needs the IMAP settings in .env."):
        try:
            docs = MailboxSource().fetch()
            if not docs:
                st.info("No unread emails with a PDF.")
        except Exception as e:
            st.error(str(e))
    for doc in docs:
        with st.spinner(f"Reading {doc.name}"):
            try:
                Pipeline(create_reader(engine), store).process(doc, read_payments(payments_text))
            except Exception as e:
                if "Could not resolve authentication" in str(e) or "No API key was provided" in str(e):
                    e = f"the {engine} reader has no API key. Add one to .env and restart, or choose another reader."
                st.error(f"{doc.name}: {e}")

st.title("Signed-document reconciliation")
inbox, evals, export = st.tabs(["Documents", "Evals", "Export"])

with inbox:
    rows = store.all()
    if not rows:
        st.info("Upload a signed PDF or load the sample inbox to start.")
    for status, column in zip(LABEL, st.columns(3)):
        column.metric(LABEL[status], sum(r["status"] == status for r in rows))
    for row in rows:
        d, t = row["decision"], row["terms"]
        with st.container(border=True):
            left, right = st.columns([3, 2])
            left.subheader(f"{row['doc_number'] or row['name']}  {LABEL[row['status']]}")
            answer, why = advice(d)
            left.write(f"**{ANSWER[answer]}:** {why}")
            if why != d["reason"]:
                left.write(d["reason"])
            left.caption(f"{row['name']}, {row['source']}, read by {row['engine']}")
            if t["amount_quote"]:
                left.markdown(f"**Read on page {t['amount_page']}:**")
                left.code(t["amount_quote"] + (f"\n{t['discount_quote']}" if t["discount_quote"] else ""), language=None)
            if d["received"] is not None:
                lines = [("Agreed", d["amount"])] + [(label, f"-{v}") for label, v in d["explained"]] + [("Received", d["received"])]
                lines.append(("Unexplained", d["open_amount"]))
                right.table({f"{'Line'}": [label for label, _ in lines], d["currency"]: [value for _, value in lines]})
            if row["verdict"]:
                right.success(f"Reviewer: {row['verdict']}")
            else:
                if row["status"] == "auto_match":
                    choices = [("Correct", "approved"), ("Wrong", "wrong")]
                elif answer == "can_pay":
                    choices = [("OK to pay", "approved"), ("Hold", "rejected")]
                else:
                    choices = [("Match it anyway", "approved"), ("Right to hold", "rejected")]
                for (label, verdict), column in zip(choices, right.columns(2)):
                    if column.button(label, key=f"{verdict}{row['id']}", width="stretch"):
                        store.set_verdict(row["id"], verdict)
                        agrees = (verdict == "approved") == (row["status"] == "auto_match" or answer == "can_pay")
                        feedback(row["run_id"], "reviewer_agrees", agrees)
                        st.rerun()

with evals:
    results = [json.loads(p.read_text()) for p in sorted((HERE / "evals/results").glob("*.json"))]
    if not results:
        st.info("Run `python -m evals.run --engine rules` first.")
    else:
        st.write("Synthetic documents with known answers. The number that matters most is wrong automatic matches: it has to be zero.")
        share = lambda v: f"{v[0]} of {v[1]}"  # noqa: E731
        st.table([{"Reader": r["engine"], "Wrong automatic matches": str(r["summary"]["wrong_auto_matches"]),
                   "Amounts read correctly": share(r["summary"]["amounts_correct"]), "Right decisions": share(r["summary"]["decisions_correct"]),
                   "Matched without a person": share(r["summary"]["matched_without_a_person"])} for r in results])
        for r in results:
            bad = [x for x in r["rows"] if not (x["decision_correct"] and x["amount_correct"])]
            with st.expander(f"{r['engine']}: {len(bad)} cases it got wrong", expanded=bool(r["summary"]["wrong_auto_matches"])):
                st.table([{"Case": x["case"], "What it checks": x["tests"], "Expected": x["want"]["status"], "Got": x["got"]["status"],
                           "Dangerous": "yes" if x["wrong_auto_match"] else ""} for x in bad])

with export:
    st.write("Matched and approved documents, in the column order of Payrails' Orders Report CSV.")
    data = orders_csv(store.settled())
    st.code(data, language=None)
    st.download_button("Download CSV", data, "orders.csv", "text/csv")
