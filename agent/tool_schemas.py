import inspect
from typing import get_type_hints

from pydantic import create_model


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