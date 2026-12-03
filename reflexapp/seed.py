"""Create the local demo accounts and starter inventory."""

from sqlalchemy import select

from .models import Account
from .store import initialize, password_hash, write


def main() -> None:
    initialize()
    with write() as session:
        for username, password, role in (
            ("user1", "password123","user"),
            ("admin1","password123","admin"),
        ):
            if session.scalar(select(Account.id).where(Account.username == username)) is None:
                session.add(Account(username=username, password_hash=password_hash(password), role=role))
    print("Demo accounts and products are ready.")


if __name__ == "__main__":
    main()