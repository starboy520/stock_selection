from dataclasses import replace

from stock_selection.config import load_config
from stock_selection.providers.fixture_provider import FixtureProvider
from stock_selection.universe import build_universe


def test_universe_includes_main_and_gem_and_excludes_star_bse_st_suspended():
    config = load_config("config.yaml")
    provider = FixtureProvider()

    stocks = build_universe(config, provider)

    assert [stock.symbol for stock in stocks] == ["000001", "000002", "300001"]


def test_universe_filters_low_liquidity_with_default_threshold():
    config = load_config("config.yaml")
    config = replace(config, universe=replace(config.universe, min_amount=2_000_000_000))
    provider = FixtureProvider()

    stocks = build_universe(config, provider)

    assert [stock.symbol for stock in stocks] == ["000001"]
