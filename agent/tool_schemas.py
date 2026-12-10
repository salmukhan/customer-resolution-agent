import inspect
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
    params = create_model(f"{fn.__name__}_params", **fields).model_json_schema()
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
                "query": {"type": "string", "description": "<your query description from tomato 1>"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}

AGENT_TOOL_SCHEMAS = [*TOOL_SCHEMAS, SEARCH_HELP_CENTER]