# drf-wallet-escrow

A Django REST Framework API for multi-currency wallets and buyer/seller escrow. It covers the parts of payment backends that are easy to get wrong: concurrent balance updates, retried requests, and an audit trail.

It's a standalone reconstruction of patterns I used on a cross-border payments platform. It contains no client code.

## Stack

Django 5.2 · Django REST Framework · SimpleJWT · PostgreSQL · pytest-django · Docker · GitHub Actions

## Domain

```
User (role: CUSTOMER | ADMIN, kyc_status) ──< Wallet (currency, balance ≥ 0) ──< LedgerEntry (signed amount, balance_after, reference)

Escrow:  FUNDED ──release (buyer)──► RELEASED      seller credited
           │  └──refund (seller)───► REFUNDED      buyer credited
           └──dispute (either)──► DISPUTED ──resolve (admin)──► RELEASED | REFUNDED
```

## How correctness is enforced

| Risk | Defence |
| --- | --- |
| Two requests spending the same balance | `SELECT … FOR UPDATE` on wallet rows inside `transaction.atomic`, plus a DB `CHECK (balance >= 0)` |
| Deadlock between A→B and B→A | Wallets are always locked in ascending id order |
| Client retries / double-clicks | `Idempotency-Key` header on money-moving POSTs. The key is reserved in the same transaction, so a concurrent duplicate blocks on the unique index and then replays the stored response. A failed request rolls back the key, so it can be retried |
| Balance drift | Every change goes through `apply_entry`, which updates the balance and writes an immutable ledger entry. Tests assert `balance == Σ entries` and that wallets plus open escrows equal total deposits |
| Settling an escrow twice | The escrow row is locked, and an explicit state check returns `409` |
| Who did what | `AuditLog` row written in the same transaction as each change. Admin-only `/api/audit/` |
| Access control | JWT auth. KYC-verified users only for transfers and escrows. Admin-only deposits, KYC changes and dispute resolution. Non-parties get `404` |

`tests/test_concurrency.py` runs the API from 8–20 threads against real Postgres. I checked that removing the row lock makes those tests fail.

## API

| Method | Path | Who |
| --- | --- | --- |
| `POST` | `/api/accounts/register/` | anyone |
| `POST` | `/api/auth/token/`, `/api/auth/token/refresh/` | anyone |
| `GET` | `/api/accounts/me/` | user |
| `POST` | `/api/accounts/{id}/kyc/` | admin |
| `GET/POST` | `/api/wallets/` | user (own wallets) |
| `GET` | `/api/wallets/{id}/`, `/api/wallets/{id}/entries/` | owner |
| `POST` | `/api/wallets/{id}/deposit/` ✱ | admin (stands in for a confirmed payment-provider callback) |
| `POST` | `/api/wallets/transfers/` ✱ | KYC-verified owner |
| `GET/POST` | `/api/escrows/` ✱ | parties / KYC-verified buyer |
| `POST` | `/api/escrows/{id}/release/` · `refund/` · `dispute/` · `resolve/` | buyer · seller · either · admin |
| `GET` | `/api/audit/?action=&object_type=&object_id=` | admin |

✱ requires an `Idempotency-Key` header.

## Running

```bash
cp .env.example .env    # set SECRET_KEY
docker compose --env-file .env up --build
docker compose exec api python manage.py createsuperuser
```

Local development:

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
docker compose up -d postgres
DEBUG=1 python manage.py migrate && DEBUG=1 python manage.py runserver
pytest
```

## Layout

```
config/     settings (env-driven, secure defaults when DEBUG is off), urls
common/     idempotency decorator + model, domain exceptions, money helpers
accounts/   custom user (role, KYC), permissions, registration
wallets/    wallet + ledger models, locking/transfer services, API
escrow/     escrow model, state transitions, API
audit/      audit log model, recorder, admin API
tests/      API, invariants and real-concurrency tests
```

## Roadmap

See [docs/ISSUES.md](docs/ISSUES.md).

## License

MIT
