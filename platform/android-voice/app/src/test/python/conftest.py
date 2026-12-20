"""Test-only DNS seam for tools.validate_https_url.

The shipped validator resolves hostnames fail-closed and refuses
answers on non-public addresses. Most existing slice tests use
fake hosts (``search.example.com``, ``x.test`` ...) with injected
fake transports and never intend a real DNS lookup, so this
autouse fixture makes the tools resolver seam answer one public
address. Tests for the DNS check itself override the seam
locally. Production code never reads this file.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _public_dns_stub(monkeypatch):
    import jumi_runtime.tools as tools

    monkeypatch.setattr(
        tools, "_resolve_host_ips", lambda host: ["93.184.216.34"]
    )
