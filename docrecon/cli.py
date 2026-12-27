# The docrecon command.
import argparse
import json
from pathlib import Path

from dotenv import load_dotenv


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    from .readers import READERS, default_reader
    db, payments, engine = (argparse.ArgumentParser(add_help=False) for _ in range(3))
    db.add_argument("--db", default="docrecon.sqlite")
    payments.add_argument("--payments", required=True, type=Path, help="CSV with the payments that arrived")
    engine.add_argument("--engine", choices=READERS, default=default_reader(), help="default: the first one that can run here")

    parser = argparse.ArgumentParser(prog="docrecon")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run", parents=[payments, engine, db], help="check a PDF, an .eml, a folder of them, or `mailbox`").add_argument("source")
    watch = sub.add_parser("watch", parents=[payments, engine, db], help="keep checking a folder or `mailbox`, and notify about every new bill")
    watch.add_argument("source")
    watch.add_argument("--every", type=int, default=60, help="seconds between checks")
    sub.add_parser("check", parents=[payments, db], help="while paying: can this bill be paid?").add_argument("number")
    decide = sub.add_parser("decide", parents=[payments, engine], help="one PDF in, one decision as JSON out, nothing saved (used by Harbor)")
    decide.add_argument("source")
    decide.add_argument("--seen", nargs="*", default=[], help="document numbers matched earlier")
    sub.add_parser("export", parents=[db], help="settled documents as a CSV in Payrails' Orders Report columns")
    return parser.parse_args(argv)


def run(args) -> None:
    from .match import read_payments
    from .pipeline import Pipeline
    from .readers import create_reader
    from .sources import create_source
    from .store import Store
    pipeline, payments = Pipeline(create_reader(args.engine), Store(args.db)), read_payments(args.payments.read_text())
    for doc in create_source(args.source).fetch():
        d = pipeline.process(doc, payments)["decision"]
        print(f"{d['status']:<11} {doc.name:<28} {d['currency']} {d['amount'] or '-':>11}  {d['reason']}")
        for label, value in d["explained"]:
            print(f"{'':<12}{label}: {value}")


def watch(args) -> None:
    from .notifiers import default_notifiers
    from .pipeline import Pipeline
    from .readers import create_reader
    from .sources import create_source
    from .store import Store
    from .watcher import Watcher
    print(f"Watching {args.source} every {args.every}s with the {args.engine} reader. Ctrl+C stops it.", flush=True)
    try:
        Watcher(create_source(args.source), args.payments, Pipeline(create_reader(args.engine), Store(args.db)), default_notifiers()).forever(args.every)
    except KeyboardInterrupt:
        pass


def check(args) -> None:
    from .advice import check as ask
    from .match import read_payments
    from .store import Store
    print(ask(args.number, read_payments(args.payments.read_text()), Store(args.db)))


def decide(args) -> None:
    from .match import read_payments
    from .pipeline import run as run_once
    from .readers import create_reader
    from .sources import create_source
    [doc] = create_source(args.source).fetch()
    decision = run_once(doc=doc, payments=read_payments(args.payments.read_text()), reader=create_reader(args.engine), seen=set(args.seen))[1]
    print(json.dumps(decision.as_dict(), indent=2))


def export(args) -> None:
    from .export import orders_csv
    from .store import Store
    print(orders_csv(Store(args.db).settled()), end="")


def main() -> None:
    load_dotenv(Path.cwd() / ".env")
    args = parse()
    {"run": run, "watch": watch, "check": check, "decide": decide, "export": export}[args.command](args)


if __name__ == "__main__":
    main()
