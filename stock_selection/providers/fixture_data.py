from __future__ import annotations

from datetime import date, timedelta

from stock_selection.models import Board, DailyBar, NewsItem, Stock


FIXTURE_START_DATE = date(2026, 4, 19)


def make_bars(
    start: float,
    step: float,
    days: int = 61,
    amount: float = 2_000_000_000,
) -> list[DailyBar]:
    start_date = FIXTURE_START_DATE

    return [
        DailyBar(
            date=(start_date + timedelta(days=index)).isoformat(),
            open=start + step * index,
            high=start + step * index + 0.8,
            low=start + step * index - 0.6,
            close=start + step * (index + 1),
            volume=100_000_000 + index * 1_000_000,
            amount=amount,
        )
        for index in range(days)
    ]


FIXTURE_STOCKS = [
    Stock(symbol="000001", name="被动龙头", board=Board.MAIN),
    Stock(symbol="000002", name="被动跟随", board=Board.MAIN),
    Stock(symbol="300001", name="创业趋势", board=Board.GEM),
    Stock(symbol="688001", name="科创样本", board=Board.STAR),
    Stock(symbol="430001", name="北交样本", board=Board.BSE),
    Stock(symbol="000003", name="ST样本", board=Board.MAIN, is_st=True),
    Stock(symbol="000004", name="停牌样本", board=Board.MAIN, is_suspended=True),
]

FIXTURE_SECTORS = {
    "000001": "被动元件",
    "000002": "被动元件",
    "300001": "机器人",
    "688001": "半导体",
    "430001": "北交主题",
    "000003": "被动元件",
    "000004": "被动元件",
}

FIXTURE_SECTOR_RETURNS = {
    "被动元件": [
        0.012,
        0.015,
        0.018,
        0.021,
        0.019,
        0.024,
        0.027,
        0.030,
        0.028,
        0.032,
        0.035,
        0.038,
        0.036,
        0.041,
        0.044,
        0.047,
        0.045,
        0.050,
        0.053,
        0.056,
    ],
    "机器人": [
        0.006,
        0.007,
        0.009,
        0.010,
        0.012,
        0.011,
        0.013,
        0.014,
        0.016,
        0.015,
        0.017,
        0.018,
        0.020,
        0.019,
        0.021,
        0.022,
        0.024,
        0.023,
        0.025,
        0.026,
    ],
    "半导体": [
        0.002,
        0.004,
        0.003,
        0.005,
        0.006,
        0.004,
        0.007,
        0.008,
        0.006,
        0.009,
        0.010,
        0.008,
        0.011,
        0.012,
        0.010,
        0.013,
        0.014,
        0.012,
        0.015,
        0.016,
    ],
    "北交主题": [
        -0.002,
        0.001,
        0.000,
        0.002,
        0.003,
        0.001,
        0.004,
        0.003,
        0.005,
        0.004,
        0.006,
        0.005,
        0.007,
        0.006,
        0.008,
        0.007,
        0.009,
        0.008,
        0.010,
        0.009,
    ],
}

FIXTURE_SECTOR_RETURN_DATES = [
    (date(2026, 5, 30) + timedelta(days=index)).isoformat()
    for index in range(20)
]

FIXTURE_NEWS = [
    NewsItem(
        date="2026-06-18",
        title="MLCC涨价带动被动元件景气度提升",
        source="fixture",
    ),
    NewsItem(
        date="2026-06-18",
        title="机器人订单增长推动产业链关注",
        source="fixture",
    ),
]
