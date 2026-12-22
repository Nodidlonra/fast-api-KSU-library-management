import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-for-tests"
os.environ["FINE_PER_DAY"] = "10"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)


def create_librarian(client):
    from app.database import SessionLocal
    from app.models import Member
    from app.security import hash_password
    db = SessionLocal()
    try:
        db.add(Member(reg_no="LIB/TEST", full_name="Test Librarian", email="librarian@example.com",
                      member_type="staff", role="librarian", password_hash=hash_password("StrongPass123!"), is_active=True))
        db.commit()
    finally:
        db.close()
    result = client.post("/v1/auth/login", json={"email":"librarian@example.com", "password":"StrongPass123!"})
    assert result.status_code == 200
    return result.json()["token"]
