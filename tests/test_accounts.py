import pytest
from rest_framework.test import APIClient

from audit.models import AuditLog
from tests.conftest import client_for, make_user

pytestmark = pytest.mark.django_db


def test_register_and_obtain_jwt():
    client = APIClient()
    res = client.post(
        "/api/accounts/register/",
        {"username": "sara", "email": "Sara@Example.com", "password": "S3cure-pass!"},
        format="json",
    )
    assert res.status_code == 201
    assert "password" not in res.data

    token = client.post(
        "/api/auth/token/", {"username": "sara", "password": "S3cure-pass!"}, format="json"
    ).data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    me = client.get("/api/accounts/me/").data
    assert me["email"] == "sara@example.com"
    assert me["kyc_status"] == "PENDING"
    assert me["role"] == "CUSTOMER"


def test_register_rejects_weak_passwords_and_duplicate_emails(alice):
    client = APIClient()
    weak = client.post(
        "/api/accounts/register/",
        {"username": "x", "email": "x@example.com", "password": "password"},
        format="json",
    )
    dup = client.post(
        "/api/accounts/register/",
        {"username": "y", "email": "ALICE@example.com", "password": "S3cure-pass!"},
        format="json",
    )
    assert weak.status_code == dup.status_code == 400


def test_only_admins_can_change_kyc_and_it_is_audited(alice, admin):
    pending = make_user("pending", verified=False)

    denied = client_for(alice).post(
        f"/api/accounts/{pending.id}/kyc/", {"kyc_status": "VERIFIED"}, format="json"
    )
    assert denied.status_code == 403

    ok = client_for(admin).post(
        f"/api/accounts/{pending.id}/kyc/", {"kyc_status": "VERIFIED"}, format="json"
    )
    assert ok.status_code == 200
    assert ok.data["kyc_status"] == "VERIFIED"

    log = AuditLog.objects.get(action="kyc.updated")
    assert log.actor == admin
    assert log.data == {"from": "PENDING", "to": "VERIFIED"}


def test_unauthenticated_requests_are_rejected():
    assert APIClient().get("/api/wallets/").status_code == 401
