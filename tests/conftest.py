import uuid
from decimal import Decimal

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User
from wallets.models import Wallet
from wallets.services import deposit


@pytest.fixture(autouse=True)
def _no_throttle_state():
    cache.clear()  # throttling counters live in the cache


def make_user(username: str, *, verified: bool = True, admin: bool = False) -> User:
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="S3cure-pass!",
        kyc_status=User.KycStatus.VERIFIED if verified else User.KycStatus.PENDING,
        role=User.Role.ADMIN if admin else User.Role.CUSTOMER,
    )


def funded_wallet(user: User, amount: str = "0", currency: str = "ETB") -> Wallet:
    wallet = Wallet.objects.create(owner=user, currency=currency)
    if Decimal(amount) > 0:
        deposit(None, wallet.id, Decimal(amount))
        wallet.refresh_from_db()
    return wallet


def client_for(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def idem() -> dict[str, str]:
    return {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}


@pytest.fixture
def alice(db) -> User:
    return make_user("alice")


@pytest.fixture
def bob(db) -> User:
    return make_user("bob")


@pytest.fixture
def admin(db) -> User:
    return make_user("admin", admin=True)
