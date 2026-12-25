"""Unit tests for Work 1: HttpsRepoTransport safety & extraction guards."""

from __future__ import annotations

import io
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.pocket_runtime.service import PocketRuntimeService
from jumi_runtime.pocket_runtime.transport import (
    HttpsRepoTransport,
    github_repo_to_tarball_url,
    validate_https_target,
)


def _make_tar_gz(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, content in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tf.addfile(info, io.BytesIO(content))
    return buf.getvalue()


class _FakeResponse:
    def __init__(self, payload: bytes, url: str, headers: dict[str, str] | None = None) -> None:
        self._buf = io.BytesIO(payload)
        self._url = url
        self.headers = headers or {"Content-Length": str(len(payload))}

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def geturl(self) -> str:
        return self._url

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class TestPocketRuntimeTransport(unittest.TestCase):
    def test_url_validation_and_github_tarball_rewrite(self) -> None:
        self.assertEqual(
            validate_https_target("https://relay.jumi.example/v1"),
            "https://relay.jumi.example/v1",
        )
        with self.assertRaises(ValueError):
            validate_https_target("https://relay.jumi.example/v1", allowed_hosts=frozenset({"github.com"}))
        self.assertEqual(
            github_repo_to_tarball_url("https://github.com/example/demo"),
            "https://codeload.github.com/example/demo/tar.gz/HEAD",
        )
        for bad in (
            "http://github.com/example/demo",
            "file:///etc/passwd",
            "https://user:pass@github.com/example/demo",
            "https://127.0.0.1/repo.tar.gz",
            "https://localhost/repo.tar.gz",
            "https://github.com/example/demo;id",
        ):
            with self.assertRaises(ValueError, msg=f"Should reject {bad}"):
                validate_https_target(bad)

    def test_rejects_oversized_archive(self) -> None:
        data = _make_tar_gz({"repo/blob.bin": os.urandom(2048)})
        self.assertGreater(len(data), 512)
        transport = HttpsRepoTransport(
            max_download_bytes=512,
            opener=lambda _req, timeout: _FakeResponse(data, "https://codeload.github.com/example/demo/tar.gz/HEAD"),
        )
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                transport.fetch_and_extract("https://github.com/example/demo", Path(td))

    def test_rejects_tar_slip_traversal(self) -> None:
        bad_tar = _make_tar_gz({"../../escape.txt": b"boom"})
        transport = HttpsRepoTransport(
            opener=lambda _req, timeout: _FakeResponse(bad_tar, "https://codeload.github.com/example/demo/tar.gz/HEAD"),
        )
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                transport.fetch_and_extract("https://github.com/example/demo", Path(td))

    def test_rejects_unsafe_redirect_target(self) -> None:
        data = _make_tar_gz({"repo/index.html": b"<h1>hi</h1>"})
        transport = HttpsRepoTransport(
            opener=lambda _req, timeout: _FakeResponse(data, "http://127.0.0.1/evil.tar.gz"),
        )
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                transport.fetch_and_extract("https://github.com/example/demo", Path(td))

    def test_end_to_end_fetch_into_pocket_runtime_service(self) -> None:
        good_tar = _make_tar_gz({"demo/index.html": b"<h1>pocket static</h1>"})
        transport = HttpsRepoTransport(
            opener=lambda _req, timeout: _FakeResponse(good_tar, "https://codeload.github.com/example/demo/tar.gz/HEAD"),
        )
        with tempfile.TemporaryDirectory() as td:
            svc = PocketRuntimeService(Path(td) / "workspaces", cloner=transport.fetch_and_extract)
            card = svc.submit_repo_link("https://github.com/example/demo")
            self.assertEqual(card.category, "static_web")
            self.assertEqual(card.support_level, "supported")
            self.assertFalse(card.can_run)  # still requires explicit approval


if __name__ == "__main__":
    unittest.main()
