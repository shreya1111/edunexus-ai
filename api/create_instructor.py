"""Provision an instructor from a trusted terminal."""

from getpass import getpass

from auth import Credentials, hasher, one
from db import Session, User

if __name__ == "__main__":
    try:
        account = Credentials(
            email=input("Email: ").strip().lower(),
            password=getpass("Password (8–128 characters): "),
        )
    except ValueError:
        raise SystemExit("Invalid email or password length.") from None
    with Session.begin() as s:
        if one(s, User, email=account.email):
            raise SystemExit("Account exists. Choose a separate instructor email.")
        s.add(
            User(
                email=account.email,
                password=hasher.hash(account.password),
                role="instructor",
            )
        )
    print("Instructor created.")
