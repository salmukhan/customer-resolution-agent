import inspect
import copy
from typing import get_type_hints

from pydantic import create_model

from agent.tools import search_help_center
from retail.tools import TOOLS


def tool_schema(fn) -> dict:
    hints = get_type_hints(fn)
    fields = {
        name: (hints[name], ...)
        for name in inspect.signature(fn).parameters
        if name != "db"
    }
    params = create_model(f"{fn.__name__}_params", **
                          fields).model_json_schema()
    params.pop("title", None)
    return {
        "type": "function",
        "function": {
            "name": fn.__name__,
            "description": inspect.getdoc(fn) or "",
            "parameters": params,
        },
    }


TOOL_SCHEMAS = [tool_schema(fn) for fn in TOOLS.values()]

SEARCH_HELP_CENTER = {
    "type": "function",
    "function": {
        "name": "search_help_center",
        "description": inspect.cleandoc(search_help_center.__doc__),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": (
                    "The customer's question in plain English, one topic per search. "
                    "Example: 'how long do I have to return a delivered item'"
                )},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}

REASON_FIELD = "call_reason"
REASON = {"type": "string",
          "description": "One short sentence: why you call this tool now."}


def with_reason(schema: dict) -> dict:
    schema = copy.deepcopy(schema)
    params = schema["function"]["parameters"]
    props = params.setdefault("properties", {})
    if REASON_FIELD in props:  # fail fast on a name clash with a real tool argument
        raise ValueError(
            f"{schema['function']['name']} already has '{REASON_FIELD}'")
    props[REASON_FIELD] = REASON
    params.setdefault("required", []).append(REASON_FIELD)
    return schema


AGENT_TOOL_SCHEMAS = [with_reason(s)
                      for s in [*TOOL_SCHEMAS, SEARCH_HELP_CENTER]]
