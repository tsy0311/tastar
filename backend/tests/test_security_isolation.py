import uuid
import pytest
from tests.conftest import make_user, headers
import app.database.models as m
from app.database.cms_models import FieldDefinition, CustomFieldValue, FieldType
from app.services.ai_service import ai_service
from app.services.integration_service import integration_service


# ---- Item 4: token type ----
def test_refresh_token_rejected_as_access(client, db, two_tenants):
    a, _ = two_tenants
    assert client.get("/api/v1/auth/me", headers=headers(a)).status_code in (200, 404)  # access works
    r = client.get("/api/v1/customers", headers=headers(a, "refresh"))
    assert r.status_code == 401


def test_access_token_accepted(client, two_tenants):
    a, _ = two_tenants
    assert client.get("/api/v1/customers", headers=headers(a)).status_code == 200


# ---- Item 3: AI chat history ----
def test_chat_history_not_readable_cross_tenant(client, two_tenants):
    a, b = two_tenants
    ai_service.conversation_history[f"user_{a.id}"] = [{"role": "user", "content": "secret-a"}]
    ai_service.conversation_history[f"{a.company_id}:{a.id}:default"] = [{"role": "user", "content": "secret-a"}]
    r = client.get("/api/v1/ai/chat/history", params={"session_id": f"user_{a.id}"}, headers=headers(b))
    assert "secret-a" not in r.text
    assert r.json().get("message_count", 0) == 0


def test_chat_history_not_deletable_cross_tenant(client, two_tenants):
    a, b = two_tenants
    key = f"{a.company_id}:{a.id}:default"
    ai_service.conversation_history[key] = [{"role": "user", "content": "x"}]
    client.delete("/api/v1/ai/chat/history", params={"session_id": f"user_{a.id}"}, headers=headers(b))
    client.delete("/api/v1/ai/chat/history", params={"session_id": key}, headers=headers(b))
    assert key in ai_service.conversation_history


# ---- Item 3: CMS ----
def _field(db, company_id):
    f = FieldDefinition(company_id=company_id, entity_type="customer", field_key="k", field_label="L",
                        field_type=FieldType.TEXT)
    db.add(f)
    db.commit()
    return f


def test_cms_field_values_cross_tenant_404(client, db, two_tenants):
    a, b = two_tenants
    f = _field(db, a.company_id)
    db.add(CustomFieldValue(field_definition_id=f.id, entity_type="customer", entity_id=uuid.uuid4(),
                            value_text="a-private"))
    db.commit()
    r = client.get(f"/api/v1/cms/fields/{f.id}/values", params={"entity_type": "customer"}, headers=headers(b))
    assert r.status_code == 404 and "a-private" not in r.text
    r = client.get(f"/api/v1/cms/fields/{f.id}/values", params={"entity_type": "customer"}, headers=headers(a))
    assert r.status_code == 200 and "a-private" in r.text, r.text


def test_cms_field_values_bad_id_404(client, two_tenants):
    a, _ = two_tenants
    r = client.get("/api/v1/cms/fields/not-a-uuid/values", params={"entity_type": "customer"}, headers=headers(a))
    assert r.status_code == 404


def test_cms_suggest_cross_tenant_404(client, db, two_tenants):
    a, b = two_tenants
    f = _field(db, a.company_id)
    r = client.post("/api/v1/cms/ai/suggest", headers=headers(b), json={
        "field_definition_id": str(f.id), "entity_type": "customer", "entity_id": str(uuid.uuid4()),
        "partial_value": "x"})
    assert r.status_code == 404


def test_cms_list_other_company_404(client, two_tenants):
    a, b = two_tenants
    r = client.get("/api/v1/cms/fields", params={"entity_type": "customer", "company_id": str(a.company_id)},
                   headers=headers(b))
    assert r.status_code == 404


# ---- Payments: foreign invoice / customer ----
def test_payment_allocation_foreign_invoice_404(client, db, two_tenants):
    a, b = two_tenants
    cust = m.Customer(company_id=a.company_id, customer_code="C1", name="c")
    db.add(cust)
    db.commit()
    inv = m.Invoice(company_id=a.company_id, customer_id=cust.id, invoice_number="I1",
                    invoice_date=__import__("datetime").date.today(), due_date=__import__("datetime").date.today(), total_amount=10, balance_amount=10, paid_amount=0,
                    subtotal=10, status="sent")
    db.add(inv)
    db.commit()
    r = client.post("/api/v1/payments", headers=headers(b), json={
        "payment_type": "received", "amount": 10, "payment_date": "2026-01-01", "payment_method": "bank",
        "allocations": [{"invoice_id": str(inv.id), "amount": 10}]})
    assert r.status_code in (404, 422), r.text
    db.expire_all()
    assert float(db.get(m.Invoice, inv.id).paid_amount or 0) == 0


# ---- Item 2: integrations ----
@pytest.fixture(autouse=True)
def _reset_integrations():
    integration_service.__init__()
    yield


def test_integration_configure_requires_admin(client, two_tenants):
    a, _ = two_tenants  # not admin
    r = client.post("/api/v1/integrations/erp/configure", headers=headers(a),
                    json={"erp_type": "generic", "base_url": "https://erp.example.test"})
    assert r.status_code == 403


@pytest.mark.parametrize("url", [
    "http://erp.example.test", "https://127.0.0.1", "https://localhost", "https://10.0.0.5",
    "https://169.254.169.254/latest", "https://[::1]/", "https://192.168.1.1", "ftp://example.test",
    "https://user:pw@example.test"])
def test_integration_rejects_unsafe_urls(client, db, url):
    admin = make_user(db, "Z", admin=True)
    r = client.post("/api/v1/integrations/erp/configure", headers=headers(admin),
                    json={"erp_type": "generic", "base_url": url, "api_key": "k"})
    assert r.status_code == 400, url


def test_integration_never_uses_server_secret(client, db, monkeypatch):
    import app.services.integration_service as svc
    monkeypatch.setattr(svc, "_resolve_public", lambda host: True)
    admin = make_user(db, "Z", admin=True)
    r = client.post("/api/v1/integrations/erp/configure", headers=headers(admin),
                    json={"erp_type": "generic", "base_url": "https://erp.example.test"})
    assert r.status_code == 400  # api_key required; no OPENAI fallback
    erp = integration_service.get(admin.company_id)
    assert erp is None or erp.erp_service is None


def test_integration_config_is_per_company(client, db, monkeypatch):
    import app.services.integration_service as svc
    monkeypatch.setattr(svc, "_resolve_public", lambda host: True)
    a = make_user(db, "A", admin=True)
    b = make_user(db, "B", admin=True)
    r = client.post("/api/v1/integrations/erp/configure", headers=headers(a),
                    json={"erp_type": "generic", "base_url": "https://erp.example.test", "api_key": "k"})
    assert r.status_code == 200, r.text
    assert client.get("/api/v1/integrations/status", headers=headers(a)).json()["integrations"]["erp"]["configured"]
    assert not client.get("/api/v1/integrations/status", headers=headers(b)).json()["integrations"]["erp"]["configured"]
    r = client.get("/api/v1/integrations/erp/inventory", headers=headers(b))
    assert r.status_code == 400


def test_email_requires_company_key_no_server_fallback(client, db, monkeypatch):
    admin = make_user(db, "Z", admin=True)
    r = client.post("/api/v1/integrations/email/configure", headers=headers(admin), json={"email_type": "sendgrid"})
    assert r.status_code == 400


def test_expired_or_tampered_token_rejected(client, two_tenants):
    from datetime import timedelta
    from app.core.security import create_access_token
    a, _ = two_tenants
    expired = create_access_token({"userId": str(a.id)}, expires_delta=timedelta(seconds=-5))
    assert client.get("/api/v1/customers", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    good = create_access_token({"userId": str(a.id)})
    assert client.get("/api/v1/customers", headers={"Authorization": f"Bearer {good[:-3]}abc"}).status_code == 401


def test_token_without_exp_rejected(client, two_tenants):
    import jwt
    from app.core.security import settings
    a, _ = two_tenants
    t = jwt.encode({"userId": str(a.id), "type": "access"}, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/customers", headers={"Authorization": f"Bearer {t}"}).status_code == 401


def test_non_admin_cannot_set_roles(client, db, two_tenants):
    a, _ = two_tenants
    r = client.put(f"/api/v1/users/{a.id}", headers=headers(a), json={"roles": ["admin"]})
    assert r.status_code == 403, r.text
    # own profile edits without roles still work
    r = client.put(f"/api/v1/users/{a.id}", headers=headers(a), json={"first_name": "New"})
    assert r.status_code == 200, r.text


def test_admin_can_set_roles(client, db):
    adm = make_user(db, "Z", admin=True)
    db.add(m.Role(company_id=adm.company_id, name="viewer"))
    db.commit()
    r = client.put(f"/api/v1/users/{adm.id}", headers=headers(adm), json={"roles": ["viewer"]})
    assert r.status_code == 200, r.text
