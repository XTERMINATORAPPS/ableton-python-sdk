# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Shared pytest fixtures - an offline fake transport so model/marshal/types are testable without Live."""

import pytest


class FakeTransport:
    """Duck-typed Transport: records calls, returns canned responses, no socket."""

    def __init__(self, responses=None):
        self.calls = []
        self.responses = dict(responses or {})
        self._obj_cache = {}

    def set(self, method, value):
        self.responses[method] = value
        return self

    def call(self, method, *args, timeout=30):
        self.calls.append((method, args))
        r = self.responses.get(method)
        return r(*args) if callable(r) else r


@pytest.fixture
def fake():
    return FakeTransport()
