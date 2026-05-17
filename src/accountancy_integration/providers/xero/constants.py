"""Xero OAuth 2.0 and Accounting API endpoints.

See: https://developer.xero.com/documentation/guides/oauth2/overview
"""

AUTHORIZE_URL = "https://login.xero.com/identity/connect/authorize"
TOKEN_URL = "https://identity.xero.com/connect/token"
CONNECTIONS_URL = "https://api.xero.com/connections"
ACCOUNTING_API_BASE = "https://api.xero.com/api.xro/2.0"

# Scopes required for bank-account setup and pushing transactions for reconciliation.
# https://developer.xero.com/documentation/guides/oauth2/scopes
DEFAULT_SCOPES = [
    "openid",
    "profile",
    "email",
    "accounting.settings",
    "accounting.transactions",
    "accounting.contacts",
    "offline_access",
]

RECONCILIATION_CONTACT_NAME = "Payment Platform (Reconciliation)"
