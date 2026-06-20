from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProviderDiagnostics:
    stocks_loaded: int = 0
    daily_bar_requests: int = 0
    daily_bar_rows: int = 0
    sector_count: int = 0
    sector_membership_count: int = 0
    sector_return_count: int = 0
    warnings: list[str] = field(default_factory=list)

    def report(self) -> dict[str, int | list[str]]:
        return {
            "stocks_loaded": self.stocks_loaded,
            "daily_bar_requests": self.daily_bar_requests,
            "daily_bar_rows": self.daily_bar_rows,
            "sector_count": self.sector_count,
            "sector_membership_count": self.sector_membership_count,
            "sector_return_count": self.sector_return_count,
            "warnings": self.warnings,
        }
