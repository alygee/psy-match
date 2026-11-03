import argparse
from getpass import getpass

from app.db.session import SessionLocal
from app.services.bootstrap import create_admin


def main() -> None:
    parser = argparse.ArgumentParser(description="Platform maintenance commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_admin_parser = subparsers.add_parser("create-admin")
    create_admin_parser.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass("Initial admin password (12+ characters): ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Passwords do not match")
    with SessionLocal() as db:
        admin = create_admin(db, args.email, password)
    print(f"Administrator created: {admin.email}")


if __name__ == "__main__":
    main()
