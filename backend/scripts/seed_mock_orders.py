"""Explicit operator seed for synthetic orders. Never updates existing orders."""

import argparse
from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import text

from app.db import make_engine
from app.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-id", type=UUID, required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--purchase-date", type=date.fromisoformat, required=True)
    parser.add_argument("--warranty-end", type=date.fromisoformat)
    args = parser.parse_args()
    if not args.reference.startswith("DEMO-") or len(args.reference) > 128:
        parser.error("Use a synthetic DEMO- reference of at most 128 characters")
    if args.purchase_date > date.today() or (
        args.warranty_end and args.warranty_end < args.purchase_date
    ):
        parser.error("Invalid purchase or warranty dates")
    engine = make_engine(Settings())
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(707)"))
            if connection.execute(
                text("SELECT 1 FROM mock_orders WHERE reference=:ref"), dict(ref=args.reference)
            ).first():
                parser.error("Reference already exists")
            connection.execute(
                text("""INSERT INTO mock_orders(id,reference,product_id,purchase_at,status,warranty_start,warranty_end)
                VALUES (:id,:ref,:product,:purchase,'delivered',:purchase,:end)"""),
                dict(
                    id=uuid4(),
                    ref=args.reference,
                    product=args.product_id,
                    purchase=args.purchase_date,
                    end=args.warranty_end,
                ),
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
