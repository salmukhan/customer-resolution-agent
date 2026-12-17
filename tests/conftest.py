from types import SimpleNamespace

import pytest

from tests.fakes import model_down


def _always_down(**kwargs):
    raise model_down()


DOWN_CLIENT = SimpleNamespace(
    chat=SimpleNamespace(completions=SimpleNamespace(create=_always_down))
)


@pytest.fixture(autouse=True)
def fallback_provider_down(monkeypatch):
    monkeypatch.setattr("agent.loop.anthropic_compat_client", lambda: DOWN_CLIENT)
