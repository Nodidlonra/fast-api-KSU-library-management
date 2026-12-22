"""Create a development librarian from environment variables."""
import os
import sys

from sqlalchemy import func

from app.database import SessionLocal, init_db
from app.models import Category, Member
from app.security import hash_password


def main() -> None:
    email = os.getenv("LIBRARIAN_EMAIL", "").strip().lower()
    password = os.getenv("LIBRARIAN_PASSWORD", "")
    reg_no = os.getenv("LIBRARIAN_REG_NO", "LIB/0001").strip()
    full_name = os.getenv("LIBRARIAN_NAME", "Library Administrator").strip()
    if not email or not password:
        print("Set LIBRARIAN_EMAIL and LIBRARIAN_PASSWORD in your .env file first.")
        sys.exit(1)
    if len(password) < 12:
        print("For this seed command, use a librarian password of at least 12 characters.")
        sys.exit(1)
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(Member).filter(func.lower(Member.email) == email).first()
        if existing:
            existing.role = "librarian"
            existing.password_hash = hash_password(password)
            existing.is_active = True
            print(f"Updated existing account {email} as librarian.")
        else:
            db.add(Member(reg_no=reg_no, full_name=full_name, email=email, member_type="staff",
                          role="librarian", password_hash=hash_password(password), is_active=True))
            print(f"Created librarian account {email}.")
        if db.query(Category).count() == 0:
            db.add_all([
                Category(name="Computer Science", description="Programming, computing and information technology"),
                Category(name="Literature", description="Fiction, novels, poetry and literary studies"),
                Category(name="Business", description="Management, finance, economics and entrepreneurship"),
                Category(name="Science", description="Natural sciences, mathematics and research"),
            ])
            print("Added sample book categories.")
        db.commit()
        print("Seed completed. Keep the librarian password private and do not commit your .env file.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
