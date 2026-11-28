import argparse
from getpass import getpass
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.models import User
from app.security import PASSWORD_HASHER
from app.settings import Settings

DEMO_ROLES = ("admin", "analyst", "support")


def seed_users(db: Session, passwords: dict[str, str]) -> int:
    if (
        set(passwords) != set(DEMO_ROLES)
        or any(not 12 <= len(value) <= 1024 or not value.strip() for value in passwords.values())
        or len(set(passwords.values())) != 3
    ):
        raise ValueError("Supply three distinct demo passwords of 12–1024 characters.")
    count = 0
    for role in DEMO_ROLES:
        stmt = (
            insert(User)
            .values(
                id=uuid4(),
                email=f"{role}@demo.invalid",
                role=role,
                password_hash=PASSWORD_HASHER.hash(passwords[role]),
            )
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User.id)
        )
        count += int(db.scalar(stmt) is not None)
    db.commit()
    return count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--enable-demo", action="store_true", required=True)
    parser.parse_args()
    try:
        settings = Settings()
    except ValidationError:
        raise SystemExit("Invalid ReviewIQ database configuration.") from None
    passwords = {role: getpass(f"Password for {role}@demo.invalid: ") for role in DEMO_ROLES}
    engine = make_engine(settings)
    try:
        with Session(engine) as db:
            print(f"Created {seed_users(db, passwords)} demo accounts. Existing accounts retained.")
    except (ValueError, SQLAlchemyError):
        raise SystemExit(
            "Demo seed failed. Check password policy and database migration."
        ) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
