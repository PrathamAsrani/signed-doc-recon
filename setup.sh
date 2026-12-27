#!/usr/bin/env bash
# Sets everything up on macOS or Linux. Safe to run again. Use --start to open the dashboard at the end.
set -euo pipefail
cd "$(dirname "$0")"

say() { printf '\n==> %s\n' "$1"; }

if ! command -v uv >/dev/null; then
  echo "uv is missing. Install it, then run ./setup.sh again:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

say "Installing Python and the dependencies"
uv sync --extra ui

if [ ! -f .env ]; then
  say "Creating .env for your keys"
  cp .env.example .env
  chmod 600 .env
fi

say "Creating the sample documents"
uv run python -m evals.cases

say "Running the tests"
uv run pytest -q

say "Scoring the offline baseline (it is expected to make 2 wrong matches)"
uv run python -m evals.run --engine rules | tail -8 || true

reader=$(uv run python -c "from dotenv import load_dotenv; load_dotenv('.env'); from docrecon.readers import default_reader; print(default_reader())")
say "Ready. Reader on this machine: $reader"
[ "$reader" = rules ] && echo "This is only the weak baseline. For real reading, add ANTHROPIC_API_KEY to .env, install and sign in to Claude Code, or add GEMINI_API_KEY and choose --engine gemini."
echo "Dashboard:   uv run streamlit run app.py"
echo "Background:  uv run docrecon watch samples --payments samples/payments.csv"

if [ "${1:-}" = "--start" ]; then
  exec uv run streamlit run app.py
fi
