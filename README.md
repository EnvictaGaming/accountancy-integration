# Accountancy Integration

Python platform that lets your **merchants** connect to major accounting providers and automatically push the last **24 hours** of financial transactions.

## Supported providers

- FreeAgent
- Xero
- QuickBooks Online
- Sage Business Cloud
- Zoho Books

## What merchants see (web journey)

1. **Merchant ID** — identify the merchant account  
2. **Choose provider** — pick their accounting software  
3. **OAuth** — sign in and grant API consent  
4. **Configure** — map bank account and nominal codes  
5. **Complete** — connection active; transactions sync on a schedule  

Open `http://localhost:3000` after starting the API.

For local development without provider OAuth apps, use **“Use demo authorisation”** on step 3.

## Architecture

```
web/static/              Customer setup UI
src/accountancy_integration/
  api/routes/            Journey, OAuth callbacks, sync triggers
  db/                    SQLite persistence (connections, tokens, sync runs)
  providers/             Per-platform adapters (push_transactions)
  services/
    merchant_transactions.py   Pull last 24h from YOUR platform (replace stub)
    transaction_push.py          Orchestrate pull → push per connection
    scheduler.py                 Background job every N minutes
```

## Setup

```powershell
cd C:\Users\Xbox.GARETHSPC\projects\accountancy-integration
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
accountancy-api
```

## Key API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/journey/providers` | List providers for UI |
| POST | `/api/journey/merchants/{id}/start` | Start connection + OAuth URL |
| GET | `/api/oauth/{provider}/callback` | OAuth redirect handler |
| POST | `/api/journey/connections/{id}/configure` | Save mapping |
| POST | `/api/sync/merchants/{id}/transactions` | Push last 24h for one merchant |
| POST | `/api/sync/run-all` | Push last 24h for all active connections |

## Integrating your transaction data

Edit `MerchantTransactionService._fetch_from_platform` in  
`src/accountancy_integration/services/merchant_transactions.py`  
to call your ledger/payments API. The sync window defaults to **24 hours** (`TRANSACTION_LOOKBACK_HOURS`).

## Xero (production-ready OAuth + bank transactions)

Xero uses the real [OAuth 2.0 authorization code flow](https://developer.xero.com/documentation/guides/oauth2/overview) and posts **Bank Transactions** for reconciliation. See [docs/XERO_SETUP.md](docs/XERO_SETUP.md) for:

- Customer setup steps in Xero  
- Developer app registration and scopes  
- How sales/fees/payouts map to `RECEIVE` / `SPEND`  

```env
XERO_CLIENT_ID=your-client-id
XERO_CLIENT_SECRET=your-client-secret
XERO_REDIRECT_URI=http://localhost:3000/api/oauth/xero/callback
```

## Production checklist

1. Register OAuth apps with each provider; set redirect URIs from `.env.example`.  
2. Xero is implemented; replace stubs for FreeAgent, QuickBooks, Sage, Zoho Books.  
3. Store tokens encrypted; use PostgreSQL instead of SQLite.  
4. Secure `/api/sync/run-all` (API key or internal network only).  
5. Embed the journey with `?merchantId=...` for logged-in merchants.
