import argparse
import sys
from getpass import getpass

from email_validator import EmailNotValidError, validate_email

from app.db.session import SessionLocal
from app.services.bootstrap import MIN_PASSWORD_LENGTH, create_admin

MAX_ATTEMPTS = 3


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def prompt_password() -> str:
    """Спрашивает пароль, пока он не подойдёт; ошибка сообщается сразу, без трейсбека."""
    for _ in range(MAX_ATTEMPTS):
        password = getpass(f"Initial admin password ({MIN_PASSWORD_LENGTH}+ characters): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters. Try again.", file=sys.stderr)
            continue
        if password != getpass("Repeat password: "):
            print("Passwords do not match. Try again.", file=sys.stderr)
            continue
        return password
    fail("Too many failed attempts; administrator was not created.")
    raise AssertionError("unreachable")


def main() -> None:
    parser = argparse.ArgumentParser(description="Platform maintenance commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_admin_parser = subparsers.add_parser("create-admin")
    create_admin_parser.add_argument("--email", required=True)
    args = parser.parse_args()

    try:
        email = validate_email(args.email, check_deliverability=False).normalized
    except EmailNotValidError:
        fail(f"Invalid e-mail: {args.email}")

    password = prompt_password()
    with SessionLocal() as db:
        try:
            admin = create_admin(db, email, password)
        except ValueError as exc:
            fail(f"Administrator was not created: {exc}")
    print(f"Administrator created: {admin.email}")


if __name__ == "__main__":
    main()
