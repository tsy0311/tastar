"""Test fixtures: temp SQLite DB, fake secrets, no network, no real credentials."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="tastar-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["JWT_SECRET"] = "test-only-jwt-secret-" + "x" * 32
os.environ["SECRET_KEY"] = "test-only-secret-key-" + "y" * 32
os.environ.pop("DEBUG", None)
for _k in ("OPENAI_API_KEY", "SENDGRID_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ[_k] = "test-server-secret-value"

import uuid
import pytest
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB, INET
from fastapi.testclient import TestClient


@compiles(JSONB, "sqlite")
def _jsonb(type_, compiler, **kw):
    return "JSON"


@compiles(INET, "sqlite")
def _inet(type_, compiler, **kw):
    return "VARCHAR(45)"


from app.main import app as fastapi_app  # noqa: E402
from app.database.connection import Base, engine, SessionLocal  # noqa: E402
import app.database.models as m  # noqa: E402
import app.database.cms_models  # noqa: E402,F401
from app.core.security import create_access_token, create_refresh_token  # noqa: E402


@pytest.fixture(autouse=True)
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    s = SessionLocal()
    yield s
    s.close()


@pytest.fixture()
def client():
    return TestClient(fastapi_app)


def make_user(db, company_name, admin=False):
    c = m.Company(name=company_name, country="US")
    db.add(c)
    db.flush()
    u = m.User(company_id=c.id, email=f"{uuid.uuid4().hex[:8]}@example.test", password_hash="x",
               first_name="T", last_name="U", status="active")
    if admin:
        r = m.Role(company_id=c.id, name="admin")
        db.add(r)
        u.roles.append(r)
    db.add(u)
    db.commit()
    return u


def headers(user, kind="access"):
    f = create_access_token if kind == "access" else create_refresh_token
    t = f({"userId": str(user.id), "companyId": str(user.company_id)})
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture()
def two_tenants(db):
    return make_user(db, "A"), make_user(db, "B")
