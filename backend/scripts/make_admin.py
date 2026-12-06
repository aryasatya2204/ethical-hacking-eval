"""Insert (atau promosikan) akun admin langsung ke database.

    python -m scripts.make_admin --email admin@contoh.com --name "Admin" --password "kataSandiKuat123"
"""
import argparse

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Admin")
    ap.add_argument("--password", required=True)
    a = ap.parse_args()

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        email = a.email.lower()
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.role, user.password_hash = "admin", hash_password(a.password)
            print(f"Akun {email} dipromosikan menjadi admin & kata sandi diperbarui.")
        else:
            db.add(User(email=email, name=a.name, password_hash=hash_password(a.password), role="admin"))
            print(f"Admin {email} dibuat.")
        db.commit()


if __name__ == "__main__":
    main()
