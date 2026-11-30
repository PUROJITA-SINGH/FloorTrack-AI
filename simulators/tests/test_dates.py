from datetime import UTC, datetime

import pytest

from simulators import common


def test_demand_is_dated_in_utc_like_the_forecast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class EarlyMorningInIndia(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is UTC:
                return datetime(2026, 11, 29, 19, 0, tzinfo=UTC)
            # The local wall clock is already on the next day.
            return datetime(2026, 11, 30, 0, 30)

    monkeypatch.setattr(common, "datetime", EarlyMorningInIndia)

    assert common.utc_today() == "2026-11-29"
