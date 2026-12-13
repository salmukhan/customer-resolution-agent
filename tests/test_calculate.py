import pytest

from retail.tools import calculate


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("2 + 2 * 3", "8.0"),
        ("-(3 - 5) * 2", "4.0"),
        ("7 / 3", "2.33"),
        ("1319.43 - 302.67 + 271.89", "1288.65"),
    ],
)
def test_valid_expression(expression, expected):
    assert calculate(None, expression) == expected


def test_power_is_rejected():
    with pytest.raises(ValueError, match=r"\*\*"):
        calculate(None, "9**9**9**9")


def test_long_expression_is_rejected():
    with pytest.raises(ValueError, match="too long"):
        calculate(None, "1+" * 50 + "1")


@pytest.mark.parametrize("expression", ["2 + x", "__import__('os')"])
def test_letters_are_rejected(expression):
    with pytest.raises(ValueError, match="Invalid characters"):
        calculate(None, expression)


@pytest.mark.parametrize("expression", ["7 // 2", "1 / 0", "(1 +", "()"])
def test_other_invalid_input_raises_value_error(expression):
    with pytest.raises(ValueError):
        calculate(None, expression)
