"""The integration calls the client as it really is; the other tests replace it with a mock that accepts any call."""

import ast
import inspect
from pathlib import Path

import pytest

from daynest import DaynestClient

INTEGRATION = Path(__file__).parents[1] / "daynest"


def _client_calls():
    """Yield every `client.method(...)`, `….client.method(...)` and `DaynestClient(...)` in the integration."""
    for path in sorted(INTEGRATION.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            where = f"{path.name}:{node.lineno}"
            if isinstance(function, ast.Name) and function.id == "DaynestClient":
                yield pytest.param("__init__", node, id=f"{where} DaynestClient")
            elif isinstance(function, ast.Attribute):
                owner = function.value
                name = owner.id if isinstance(owner, ast.Name) else getattr(owner, "attr", None)
                if name in ("client", "_client"):
                    yield pytest.param(function.attr, node, id=f"{where} {function.attr}")


CALLS = list(_client_calls())


def test_the_calls_are_found():
    """An empty list would make the check below pass without checking anything."""
    assert {"__init__", "async_get_dashboard", "async_snooze_task"} <= {call.values[0] for call in CALLS}


@pytest.mark.parametrize(("method", "call"), CALLS)
def test_the_client_accepts_the_call(method, call):
    """The method exists and takes these arguments."""
    signature = inspect.signature(getattr(DaynestClient, method))
    unpacked = any(isinstance(arg, ast.Starred) for arg in call.args) or any(k.arg is None for k in call.keywords)
    bind = signature.bind_partial if unpacked else signature.bind
    bind(None, *call.args, **{keyword.arg: keyword.value for keyword in call.keywords if keyword.arg})
