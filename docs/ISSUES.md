# Known gaps / planned work

Each item below can be opened as a GitHub issue.

## Bugs

### Invalid `?status=` filter on escrows silently returns nothing
`GET /api/escrows/?status=funded` works (it's upper-cased), but `?status=open` or a typo returns an empty list instead of a `400`, which looks like "you have no escrows".
**Done when:** unknown values are rejected with a `400` listing the valid statuses, with a test.

### Auth endpoints use the general 120/min throttle
`/api/auth/token/` and `/api/accounts/register/` fall under the default `UserRateThrottle` (per IP for anonymous users). That's far too generous for login attempts.
**Done when:** a scoped throttle (for example 5/min per IP and username) applies to the token endpoint, with a test.

## Features

- **Escrow auto-release.** Release automatically after an inspection period unless disputed (`release_after` field plus a scheduled management command or Celery beat).
- **Platform fee on release.** Credit a configurable percentage to a platform wallet, with its own ledger entries.
- **Withdrawals.** Debit a wallet into a `PENDING` payout, then confirm or fail it from a provider callback.
- **Currency conversion** between a user's wallets using stored rates, with the rate recorded on the ledger entries.
- **OpenAPI schema** via drf-spectacular.

## Maintenance

- **Expire idempotency records** after 24h with a cleanup command. The table currently grows forever.
- **Reconciliation command** that checks `balance == Σ ledger entries` for every wallet and reports drift. The tests check this invariant, but production has no check yet.
