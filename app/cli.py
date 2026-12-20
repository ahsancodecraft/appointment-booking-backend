import argparse
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models import User, UserRole
from app.repositories import SqlUserRepository

password_hash = PasswordHash.recommended()
email_adapter = TypeAdapter(EmailStr)


def create_provider(email: str) -> None:
    try:
        normalized_email = str(email_adapter.validate_python(email)).lower()
    except ValidationError as error:
        raise SystemExit("Enter a valid email address.") from error

    password = getpass("Provider password (minimum 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")

    with SessionLocal() as session:
        if SqlUserRepository(session).get_by_email(normalized_email):
            raise SystemExit("That email address is already registered.")
        session.add(
            User(
                email=normalized_email,
                hashed_password=password_hash.hash(password),
                role=UserRole.PROVIDER,
            )
        )
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise SystemExit("That email address is already registered.") from error
    print(f"Provider account created for {normalized_email}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Appointment booking operator commands.")
    commands = parser.add_subparsers(dest="command", required=True)
    provider = commands.add_parser("create-provider", help="Create a provider account.")
    provider.add_argument("email")
    arguments = parser.parse_args()

    if arguments.command == "create-provider":
        create_provider(arguments.email)


if __name__ == "__main__":
    main()
