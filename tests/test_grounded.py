import pytest

from agent.gate import AccessDenied, check_grounded


def test_typed_email_is_grounded_in_any_case():
    check_grounded({"email": "noah@example.com"}, "Hi, my email is Noah@Example.com")


def test_email_the_customer_never_typed_is_denied():
    with pytest.raises(AccessDenied):
        check_grounded({"email": "noah@example.com"}, "Hi, where is my order?")


def test_every_value_must_be_typed():
    args = {"first_name": "Noah", "last_name": "Patel", "zip": "10108"}
    with pytest.raises(AccessDenied):
        check_grounded(args, "I'm Noah Patel")


def test_empty_value_is_never_grounded():
    with pytest.raises(AccessDenied):
        check_grounded({"first_name": "", "last_name": "", "zip": ""}, "Hi")
