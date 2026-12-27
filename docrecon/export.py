# Settled documents as a CSV in the columns of Payrails' Orders Report.
import csv
import io

from .models import money

# Column order from https://docs.payrails.com/docs/analytics-and-reporting/upload-files/orders-report
ORDERS_V1 = ["provider", "provider_account", "acquirer", "provider_reference", "type", "created_at", "timezone", "currency",
             "amount", "order_reference", "transaction_reference", "holder_reference", "auth_code", "arn", "rrn"]


def orders_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, ORDERS_V1, extrasaction="ignore", restval="", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        for p in row["payments"]:
            gross = str(money(p["amount"]) + money(p["fee"]))
            writer.writerow({**p, "amount": gross, "order_reference": row["doc_number"]})
    return out.getvalue()
