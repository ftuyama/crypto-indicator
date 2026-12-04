import pytest

from crypto_indicator.notify import format_price


@pytest.mark.parametrize(
    ("price", "expected"),
    [
        (49493.08, "$49,493"),
        (1555.84, "$1,556"),
        (8.297, "$8.30"),
        (0.0039, "$0.0039"),
        (0.0, "$0"),
    ],
)
def test_format_price(price, expected):
    assert format_price(price) == expected
