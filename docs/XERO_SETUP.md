# Xero integration — customer journey for reconciliation

This guide follows [Xero OAuth 2.0](https://developer.xero.com/documentation/guides/oauth2/overview) and posts **Bank Transactions** so your customer can **reconcile** them in Xero against their bank feed.

## What your customer does

1. **Choose Xero** in the setup wizard.
2. **Sign in to Xero** (`login.xero.com`) and approve the app for their organisation(s).
3. **Select organisation** (if they have more than one Xero company).
4. **Configure reconciliation**:
   - **Bank account** — the Xero bank account where transactions should appear (must match the account they reconcile in Xero).
   - **Sales account code** — revenue nominal code for card sales (must **not** be the same code as the bank account).
   - **Fees account code** — expense code for processing fees, refunds, and payouts.
5. **Activate** — we push the last **24 hours** of merchant transactions as Xero bank transactions (`RECEIVE` / `SPEND`).

In Xero, the customer opens **Banking → Bank rules / Reconcile** and matches these transactions to their bank statement lines.

## Developer setup (Xero app)

1. Create an app at [Xero Developer](https://developer.xero.com/app/manage).
2. Set **OAuth 2.0 redirect URI** to match `.env`:
   ```
   http://localhost:3000/api/oauth/xero/callback
   ```
3. Copy **Client id** and **Client secret** into `.env`:
   ```
   XERO_CLIENT_ID=...
   XERO_CLIENT_SECRET=...
   ```
4. Enable scopes used by this app:
   - `openid` `profile` `email`
   - `accounting.settings` — list bank accounts
   - `accounting.transactions` — create bank transactions
   - `accounting.contacts` — reconciliation contact
   - `offline_access` — refresh tokens (30 min access token, 60 day refresh)

## How the backend implements OAuth 2.0

| Step | Endpoint | Implementation |
|------|----------|----------------|
| Authorize | `GET login.xero.com/identity/connect/authorize` | `XeroOAuthClient.build_authorization_url` |
| Token | `POST identity.xero.com/connect/token` | Code exchange + refresh |
| Tenants | `GET api.xero.com/connections` | After OAuth; customer picks `tenantId` |
| API calls | `api.xero.com/api.xro/2.0/*` | Header `xero-tenant-id: {tenantId}` |

## Reconciliation mapping

| Merchant transaction | Xero type | Line item account |
|---------------------|-----------|-------------------|
| Sale (positive) | `RECEIVE` | Sales account code |
| Fee | `SPEND` | Fees account code |
| Refund / payout (negative) | `SPEND` | Fees account code |

Each transaction uses a dedicated Xero contact: **Payment Platform (Reconciliation)**.

Idempotency: `Idempotency-Key` = merchant transaction id (safe retries).

## References

- [OAuth 2.0 overview](https://developer.xero.com/documentation/guides/oauth2/overview)
- [Authorization code flow](https://developer.xero.com/documentation/guides/oauth2/auth-flow)
- [Bank Transactions API](https://developer.xero.com/documentation/api/accounting/banktransactions)
- [OAuth 2.0 FAQs](https://developer.xero.com/faq/oauth2) (token lifetimes, redirect URIs)
