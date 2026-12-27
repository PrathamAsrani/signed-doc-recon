# Instructions for coding agents

This repo reads bills from PDFs and emails, checks them against payments, and tells a person whether each bill can be paid.

## Set up
1. Run `./setup.sh`. It installs, creates `.env` and samples, tests, and prints which reader works here. It is safe to run again.
2. If `uv` is missing, show the user the install command the script prints and ask before running it.
3. If the reader is `rules`, tell the user how to get a better one. The user puts keys in `.env`. Never ask for a key in chat, and never print `.env`.
4. Start the dashboard with `uv run streamlit run app.py`.
5. Offer the background check: `uv run docrecon watch samples --payments samples/payments.csv`. Use `mailbox` instead of `samples` only after the user has filled in `IMAP_*`.

## Rules for changes
- The model only reads. All money decisions stay in `docrecon/match.py` and `docrecon/advice.py`, as plain code.
- Nothing in this repo may pay, approve a payment, or change a mailbox.
- A new reader, source or notifier is a new class. Don't add branches to existing ones.
- Use single-line `#` comments only, no docstrings.
- Keep documents, names and numbers invented. Never commit `.env`, `*.sqlite` or real bills.
- Before you finish: `uv run pytest`, and `uv run python -m evals.run` with zero wrong automatic matches. `rules` is expected to have 2.
