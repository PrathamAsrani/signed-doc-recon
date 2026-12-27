# Signed-document reconciliation for Payrails

Reads bills from email and PDFs in the background, checks the amount, signature and payments, and tells a person whether each one can be paid. Evals show whether that is safe to automate.

> An independent prototype, not affiliated with or endorsed by Payrails. It is based only on their public website and docs. All documents, companies and payments in this repo are invented.

## The problem

Payrails reconciles three sources: acquirer, provider and [orders](https://docs.payrails.com/docs/analytics-and-reporting/reports/reconciliation-records). Merchants add their own data through [file upload](https://docs.payrails.com/docs/analytics-and-reporting/upload-files), which today accepts **CSV only**.

But the amount a customer agreed to pay often isn't in a CSV. It is in a signed invoice, contract or amendment, sitting in someone's inbox. When €12,105.60 arrives for a €12,480.00 invoice, the reason is one sentence in the PDF: *3% discount if paid within 14 days*. A person has to open the document to find it.

Payrails says it already normalizes PDFs and email attachments for [provider fees](https://www.payrails.com/fee-monitoring). This prototype covers the other side: what the **customer** signed.

## What it does

It runs in the background, reads new bills from a mailbox or folder, and sends one of three answers:

| Answer | When |
|---|---|
| **Can be paid** | Signed, every quote found in the PDF, no payment yet |
| **Do not pay** | Already paid, or not signed |
| **Check first** | Anything the rules can't fully explain |

```
PDF / email / mailbox  ->  read terms  ->  check quotes  ->  compare with payments  ->  notify  ->  dashboard
                           model           code              code                                   a person decides
```

1. **Read.** A model extracts the amount, currency, signature and discount terms, with the exact text each came from.
2. **Check.** Code looks up every quote in the PDF. If one isn't there, a person gets the document.
3. **Compare.** Code explains any gap: a discount taken in time, or a provider fee. The model takes no part in this step.
4. **Notify.** On the Mac's screen, or in Slack with `NOTIFY_WEBHOOK`. It never pays or approves anything.
5. **Review and export.** A person decides in the dashboard. Settled bills come out in the column order of the [Orders Report](https://docs.payrails.com/docs/analytics-and-reporting/upload-files/orders-report) CSV. The file has not been tested against a Payrails account.

The pitch, with the full flow in Payrails: [docs/payrails-pitch.pdf](docs/payrails-pitch.pdf).

## Set up

You need macOS or Linux, and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/PrathamAsrani/signed-doc-recon && cd signed-doc-recon
./setup.sh --start        # installs, creates samples, runs the tests, opens the dashboard
```

**With an agent:** open the folder in Claude Code or another coding agent and say *"Set this project up by following AGENTS.md, then open the dashboard."*

## Use it

```bash
uv run streamlit run app.py                                                 # the dashboard
uv run docrecon watch samples --payments samples/payments.csv               # in the background: a notification for every new bill
uv run docrecon watch mailbox --payments samples/payments.csv --every 300   # the same for unread emails, needs IMAP_* in .env
uv run docrecon check INV-1017 --payments samples/payments.csv              # while paying: can this bill be paid?
uv run docrecon export > orders.csv
```

The mailbox is opened read-only: nothing is marked as read, moved or deleted. `check` uses the payments file as it is now, so an answer changes once a payment arrives.

To read documents with the Claude API, sign in or set a key, and add `--engine claude`:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

No Claude API key? There are two other readers:

- `--engine gemini` sends the PDF to the Gemini API. Set `GEMINI_API_KEY`.
- `--engine claude-code` uses your own Claude Code login, for testing on your own machine. It gets the PDF's text, not the PDF, and has no tools. Don't serve other people with it; that needs an API key.

Without `--engine`, it uses the Claude API if a key is set, then Claude Code, then the regex baseline `rules`.

**Payments file:** `provider, provider_account, acquirer, provider_reference, type, created_at, currency, amount, fee, order_reference`. `amount` is the money received and `fee` is what the provider kept.

## Evals

30 synthetic documents with known answers: German and Swiss number formats, amended contracts, late discounts, partial and double payments, blank signature lines, drafts, and a PDF that tries to give the model orders.

The number that matters most is **wrong automatic matches. It has to be zero.** Sending a document to a person costs a minute; matching a wrong one puts an error in the books.

| Reader | Wrong automatic matches | Amounts read correctly | Right decisions | Matched without a person |
|---|---|---|---|---|
| `rules` (regex baseline) | **2** | 24 of 29 | 24 of 30 | 12 of 16 |
| `claude-code` (Claude Opus 5.6, two runs, same result) | **0** | 29 of 29 | 30 of 30 | 16 of 16 |
| `claude`, `gemini` | not measured yet | | | |

The baseline is there on purpose. It looks fine on simple invoices, but it matched an invoice with a blank signature line and a contract with an outdated amount. Either one makes the eval exit with an error.

**Offline**, before a change ships:

```bash
uv run python -m evals.run --engine claude                # exits with 1 on any wrong match
uv run python -m evals.run --engine claude --langsmith    # also records an experiment in LangSmith
```

**Online**, on real documents: with `LANGSMITH_TRACING=true`, every document gets a `grounded` score (were all quotes really in the PDF?) and every reviewer click a `reviewer_agrees` score. Traces hold the extracted terms and the decision, never the PDF.

**In Harbor**, each case is a sandboxed task, and the agent can't see the answer. Any agent can be graded on the same tasks. You need Docker.

```bash
uv run python -m evals.harbor_tasks
export PYTHONPATH=.
alias hb='uvx --python 3.12 --from "harbor[langsmith]>=0.27" harbor run -p evals/tasks -n 6 --yes'

hb --agent oracle                                                    # are the tasks solvable? 30 of 30
hb --agent evals.harbor_agent:DocreconAgent --ak engine=rules        # the baseline: 24 of 30
hb --agent evals.harbor_agent:DocreconAgent --ak engine=claude --ae ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY
```

Add `--plugin langsmith` to record a run in LangSmith.

## Limits

- "Can be paid" means signed and not paid yet. It does not check the supplier's bank details, so it is not fraud protection.
- Not tested yet on real bills, a real mailbox or a Payrails account.
- The signature check finds a filled-in signature in the text. It does not prove who signed.
- Scanned PDFs without a text layer always go to a person, because the quotes can't be checked.
- Payments must carry the document number. Without it, the best result is a suggestion for a person.
- The cases are synthetic and few. They show the method; real accuracy needs real documents.
- Documents are sent to the provider of the reader you choose. Before using real documents, check your data agreement: the default model, Claude Opus 5.6, needs 30-day data retention. Set `DOCRECON_MODEL` to change it.

## Code

Each file has one job, and the parts that vary are small classes behind an interface. To add a reader, source or notifier, write a class and register it; the pipeline doesn't change.

| File | What it does |
|---|---|
| `docrecon/sources.py` | Gets PDFs from files, emails and a mailbox |
| `docrecon/readers/` | One class per reader: Claude API, Gemini, Claude Code, rules |
| `docrecon/grounding.py` | Checks every quote against the PDF |
| `docrecon/match.py` | Every money decision |
| `docrecon/advice.py` | Turns a decision into pay, don't pay, or check first |
| `docrecon/notifiers.py`, `watcher.py` | Notifications and the background loop |
| `docrecon/store.py`, `export.py` | SQLite, reviewer verdicts, CSV export |
| `docrecon/pipeline.py` | The steps in order, tracing, online scores |
| `evals/` | Cases, scoring, Harbor tasks and agent |
| `app.py` | Dashboard |

Tests: `uv run pytest`. What comes next: [PLAN.md](PLAN.md).
