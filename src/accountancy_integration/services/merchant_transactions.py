import uuid
from datetime import datetime, timedelta, timezone

from accountancy_integration.config import settings
from accountancy_integration.domain.models import FinancialTransaction, Money


class MerchantTransactionService:
    """
    Pulls financial transactions for a merchant from your core platform.

    Replace `_fetch_from_platform` with your real merchant/ledger API.
  """

    def fetch_last_window(
        self,
        merchant_id: str,
        *,
        hours: int | None = None,
        end: datetime | None = None,
    ) -> tuple[list[FinancialTransaction], datetime, datetime]:
        lookback = hours if hours is not None else settings.transaction_lookback_hours
        window_end = end or datetime.now(timezone.utc)
        window_start = window_end - timedelta(hours=lookback)
        transactions = self._fetch_from_platform(merchant_id, window_start, window_end)
        return transactions, window_start, window_end

    def _fetch_from_platform(
        self,
        merchant_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> list[FinancialTransaction]:
        # Demo data — wire to your transaction store in production.
        now = datetime.now(timezone.utc)
        if now < window_start or now > window_end + timedelta(minutes=1):
            return []

        samples = [
            ("sale", 125.50, "Card payment — Order #1042"),
            ("sale", 89.00, "Card payment — Order #1043"),
            ("fee", -2.15, "Processing fee — Order #1042"),
            ("refund", -45.00, "Refund — Order #1038"),
            ("payout", -167.35, "Daily settlement payout"),
        ]
        txs: list[FinancialTransaction] = []
        for idx, (tx_type, amount, desc) in enumerate(samples):
            occurred = window_end - timedelta(hours=idx + 1)
            if occurred < window_start:
                continue
            txs.append(
                FinancialTransaction(
                    id=f"{merchant_id}-tx-{window_end.date()}-{idx}",
                    merchantId=merchant_id,
                    occurredAt=occurred,
                    description=desc,
                    amount=Money(amount=amount, currency="GBP"),
                    type=tx_type,  # type: ignore[arg-type]
                    reference=f"REF-{1040 + idx}",
                )
            )
        return txs
