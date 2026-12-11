# tests/fakes.py
import json
from types import SimpleNamespace as NS


def _response(message):
    return NS(choices=[NS(message=message)], usage=NS(prompt_tokens=0, completion_tokens=0))


def tool_call(call_id: str, name: str, args: dict):
    call = NS(id=call_id, function=NS(name=name, arguments=json.dumps(args)))
    return _response(NS(content=None, tool_calls=[call]))


def text(content: str):
    return _response(NS(content=content, tool_calls=None))


class FakeClient:
    """Plays back scripted model responses, one per API call."""

    def __init__(self, *responses):
        self._responses = iter(responses)
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kwargs):
        return next(self._responses)
