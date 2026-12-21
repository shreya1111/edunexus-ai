from auth import User, hasher, one
from db import PROD, Session

if __name__ == "__main__":
    if PROD:
        raise SystemExit("Seed disabled in production")
    with Session.begin() as s:
        for role in ["instructor", "student"]:
            email = role + "@demo.test"
            if not one(s, User, email=email):
                s.add(
                    User(email=email, password=hasher.hash("LearnHere!24"), role=role)
                )
    print("Demo users ready")
