# Pitch video, about 3 minutes

**Before recording:** run both evals so the Evals tab has two rows, delete `docrecon.sqlite`, start `uv run streamlit run app.py`, and choose the `claude-code` reader (or `gemini`, once its eval passes). Say only numbers that are on the screen.

| Time | Show | Say |
|---|---|---|
| 0:00 | `samples/INV-1011.pdf` next to the payment of €12,105.60 | "A customer signed for 12,480 euros and 12,105.60 arrived. Every system calls this a discrepancy. The answer is one line in this PDF." |
| 0:20 | Payrails' upload docs, "CSV only" | "Payrails already matches orders, payments and settlements. The document the customer signed isn't one of those sources." |
| 0:40 | Click **Load the sample inbox** | "Two PDFs and two emails go in." |
| 0:55 | INV-1011 | "It read the amount and the discount, and shows the exact line. Code did the math: the discount explains every cent, so it's matched." |
| 1:20 | INV-1025 | "Paid in full, but the signature line is blank. It's rejected." |
| 1:35 | INV-1017, click **Right to hold** | "Half is still open, so a person decides. That click becomes eval data." |
| 1:45 | Terminal: `docrecon watch` on a folder with a new, unpaid bill | "It also runs in the background. A new bill comes in, and I get the answer before I pay." |
| 1:55 | **Evals** tab | "How do we know it's safe? 30 documents with known answers. A simple reader looks fine, until you see it matched two it shouldn't have. We count that number first." |
| 2:25 | LangSmith experiment, then the Harbor result | "Every version is graded on the same cases before it ships." |
| 2:40 | **Export** tab | "The result is a CSV in your Orders Report columns." |
| 2:50 | PLAN.md, the pilot | "Next step: one merchant, 200 documents, and shadow mode. Nothing is matched until the numbers say so." |

**One line per person**
- **CFO:** fewer open items at month-end, and every match points to a signed line.
- **CTO:** a small codebase, one model call per document, and no model in the money decision.
- **Head of Data:** offline and online evals from day one, and `manually_reconciled` as future labels.
