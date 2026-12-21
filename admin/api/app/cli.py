"""Command line: python -m app.cli <command>

  create-user   Create a user (prompts for the password). First run: create the Owner.
  seed          Load the catalogue and settings the website shows today.
  check-leads   Flag unanswered leads and send alerts (for cron, if the in-process job is off).
"""

import argparse
import getpass
import sys

from sqlalchemy import func, select

from .db import SessionLocal
from .leads import check_unanswered
from .models import ROLES, User
from .security import MIN_PASSWORD_LENGTH, hash_password
from .seed import seed_catalogue


def create_user(args) -> int:
    password = args.password or getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Use at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        if db.scalar(select(User).where(func.lower(User.email) == args.email.lower())):
            print("A user with this email exists.", file=sys.stderr)
            return 1
        db.add(User(name=args.name, email=args.email.lower(), role=args.role, password_hash=hash_password(password)))
        db.commit()
    print(f"Created {args.role} {args.email}. Two-factor setup happens at first sign-in.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("create-user")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--role", choices=ROLES, default="owner")
    p.add_argument("--password", help="for scripts; prompts when omitted")
    sub.add_parser("seed")
    sub.add_parser("check-leads")
    args = parser.parse_args(argv)

    if args.cmd == "create-user":
        return create_user(args)
    with SessionLocal() as db:
        if args.cmd == "seed":
            done = seed_catalogue(db)
            print("Seeded: " + (", ".join(done) if done else "nothing new"))
        elif args.cmd == "check-leads":
            print("Flagged:", check_unanswered(db) or "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
