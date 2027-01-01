from __future__ import annotations

import os
import tempfile

# Force isolated SQLite database for test runs before importing app modules
_TEST_DB = os.path.join(tempfile.gettempdir(), "dcc_pytest.db")
if os.path.exists(_TEST_DB):
    os.remove(_TEST_DB)

os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["ENVIRONMENT"] = "development"
os.environ["RFID_ADAPTER_MODE"] = "simulated"

from fastapi.testclient import TestClient  # noqa: E402
import pytest  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.seed import seed_database  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    seed_database(db)
    # Pytest-only Super Admin fixture (never in production seed.py)
    if not db.query(User).filter(User.role == "SUPER_ADMIN").first():
        db.add(
            User(
                email="pytest.superadmin@denturecare.demo",
                password_hash=hash_password("PytestAdmin#2027!"),
                full_name="Pytest Super Admin",
                role="SUPER_ADMIN",
                admin_code="D360-TEST-001",
                preferred_language="en",
                is_active=True,
                is_sample_data=True,
            )
        )
        db.commit()
    db.close()
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists(_TEST_DB):
        try:
            os.remove(_TEST_DB)
        except OSError:
            pass
