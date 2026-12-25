"""Smoke tests verifying the package structure is importable."""

from contextlib import AbstractAsyncContextManager

from daynest import (
    DaynestAuthError,
    DaynestClient,
    DaynestCommunicationError,
    DaynestError,
    DaynestMalformedResponseError,
    DaynestNotFoundError,
    DaynestServerUnavailableError,
    DaynestTimeoutError,
)


def test_exception_hierarchy() -> None:
    assert issubclass(DaynestAuthError, DaynestError)
    assert issubclass(DaynestCommunicationError, DaynestError)
    assert issubclass(DaynestTimeoutError, DaynestCommunicationError)
    assert issubclass(DaynestServerUnavailableError, DaynestCommunicationError)
    assert issubclass(DaynestMalformedResponseError, DaynestError)
    assert issubclass(DaynestNotFoundError, DaynestError)


def test_client_context_manager_protocol() -> None:
    client = DaynestClient(base_url="https://api.example", integration_key="key")
    assert isinstance(client, AbstractAsyncContextManager)
