"""MCP bearer token file and its CLI. Anything unclear must be refused."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import stat
import time
from pathlib import Path

import pytest

from kerotrack.bootstrap import reset_bootstrap_cache
from kerotrack.cli import main
from kerotrack.mcp.tokens import TokenStore

TOKEN = "mcpf_" + "A" * 43


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _entry(**overrides) -> dict:
    entry = {
        "name": "laptop",
        "hash": _digest(TOKEN),
        "created_at": 1790000000.0,
        "expires_at": None,
        "servers": ["kerotrack"],
    }
    entry.update(overrides)
    return entry


def _write(path: Path, *entries) -> None:
    path.write_text(json.dumps({"tokens": list(entries)}), encoding="utf-8")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "tokens.json"


@pytest.fixture
def store(path: Path) -> TokenStore:
    return TokenStore(path, "kerotrack")


def test_add_then_verify(store: TokenStore, path: Path) -> None:
    token = store.add("laptop")
    assert token.startswith("mcpf_")
    assert len(token) == len("mcpf_") + 43
    assert "=" not in token
    assert store.verify(token) == "laptop"
    text = path.read_text(encoding="utf-8")
    assert token not in text
    assert token.removeprefix("mcpf_") not in text


def test_reads_external_format(store: TokenStore, path: Path) -> None:
    path.write_text(
        '{"tokens": [{"name": "laptop", "hash": "' + _digest(TOKEN) + '", '
        '"created_at": 1790000000.0, "expires_at": null, '
        '"servers": ["kerotrack"]}]}',
        encoding="utf-8",
    )
    assert store.verify(TOKEN) == "laptop"


@pytest.mark.parametrize(
    "servers, accepted",
    [
        (None, True),
        (["kerotrack"], True),
        (["other"], False),
        ([], False),
        ("kerotrack", False),
        ({"kerotrack": True}, False),
    ],
)
def test_scope(store: TokenStore, path: Path, servers, accepted: bool) -> None:
    _write(path, _entry(servers=servers))
    assert store.verify(TOKEN) == ("laptop" if accepted else None)


def test_scope_absent(store: TokenStore, path: Path) -> None:
    entry = _entry()
    del entry["servers"]
    del entry["expires_at"]
    _write(path, entry)
    assert store.verify(TOKEN) == "laptop"


@pytest.mark.parametrize(
    "expires_at, accepted",
    [
        (1.0, False),
        (time.time() + 3600, True),
        (None, True),
        ("tomorrow", False),
        (True, False),
        (float("nan"), False),
        (float("inf"), False),
        (10**400, False),
    ],
)
def test_expiry(store: TokenStore, path: Path, expires_at, accepted: bool) -> None:
    _write(path, _entry(expires_at=expires_at))
    assert store.verify(TOKEN) == ("laptop" if accepted else None)


@pytest.mark.parametrize(
    "content",
    [
        None,
        b"",
        b"{",
        b"[]",
        b'{"tokens": {}}',
        b'{"tokens": ["x"]}',
        b"\xff\xfe\x00",
        json.dumps({"tokens": [_entry()]}).encode("utf-16"),
        b"[" * 100_000,
    ],
)
def test_fails_closed(store: TokenStore, path: Path, content: bytes | None) -> None:
    if content is not None:
        path.write_bytes(content)
    assert store.verify(TOKEN) is None


@pytest.mark.parametrize(
    "bad",
    [
        {"hash": 5},
        {"hash": None},
        {"hash": "é" * 64},
        {"name": None},
        {"name": 7},
        {"name": "  "},
    ],
)
def test_unusable_entry_is_refused(store: TokenStore, path: Path, bad) -> None:
    _write(path, _entry(**bad))
    assert store.verify(TOKEN) is None


@pytest.mark.parametrize("token", [None, "", 5, "mcpf_é", "mcpf_\udcff", "mcpf_wrong"])
def test_bad_token_is_refused(store: TokenStore, path: Path, token) -> None:
    _write(path, _entry())
    assert store.verify(token) is None


def test_bad_entry_does_not_block_good_one(store: TokenStore, path: Path) -> None:
    _write(path, "x", _entry(hash="é"), _entry())
    assert store.verify(TOKEN) == "laptop"


def test_every_hash_is_compared(
    store: TokenStore, path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(path, _entry(), _entry(name="b", hash=_digest("b")), _entry(name="c", hash=_digest("c")))
    calls = []
    monkeypatch.setattr(
        "kerotrack.mcp.tokens.hmac.compare_digest",
        lambda a, b: calls.append(a) or a == b,
    )
    assert store.verify(TOKEN) == "laptop"
    assert len(calls) == 3


def test_recovers_without_restart(store: TokenStore, path: Path) -> None:
    token = store.add("laptop")
    saved = path.read_bytes()
    path.unlink()
    assert store.verify(token) is None
    path.write_bytes(saved)
    assert store.verify(token) == "laptop"


def test_logs_never_carry_token_or_hash(
    store: TokenStore, path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path.write_text('{"hash": "' + _digest(TOKEN), encoding="utf-8")
    with caplog.at_level(logging.DEBUG):
        assert store.verify(TOKEN) is None
    assert any(r.levelno == logging.ERROR for r in caplog.records)
    assert TOKEN[:10] not in caplog.text
    assert _digest(TOKEN)[:10] not in caplog.text


@pytest.mark.parametrize("name", ["laptop", "", "   "])
def test_duplicate_and_blank_names_refused(store: TokenStore, name: str) -> None:
    store.add("laptop")
    with pytest.raises(ValueError):
        store.add(name)


@pytest.mark.parametrize("ttl_days", [0, -1, 10**400])
def test_unusable_ttl_refused(store: TokenStore, path: Path, ttl_days: int) -> None:
    with pytest.raises(ValueError):
        store.add("laptop", ttl_days=ttl_days)
    assert not path.exists()


def test_ttl_sets_expiry(store: TokenStore) -> None:
    before = time.time()
    token = store.add("laptop", ttl_days=1)
    assert store.verify(token) == "laptop"
    [item] = store.list()
    assert before + 86400 <= item["expires_at"] <= time.time() + 86400
    assert item["expired"] is False


@pytest.mark.parametrize("content", [b"{", b"[]", b'{"tokens": {}}', b"\xff"])
def test_add_refuses_to_overwrite_unreadable_file(
    store: TokenStore, path: Path, content: bytes
) -> None:
    path.write_bytes(content)
    with pytest.raises(ValueError):
        store.add("laptop")
    with pytest.raises(ValueError):
        store.revoke("laptop")
    with pytest.raises(ValueError):
        store.list()
    assert path.read_bytes() == content


def test_rewrite_keeps_what_it_does_not_understand(
    store: TokenStore, path: Path
) -> None:
    path.write_text(
        json.dumps({"version": 1, "tokens": ["x", _entry()]}), encoding="utf-8"
    )
    store.add("phone")
    assert store.revoke("phone") is True
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "version": 1,
        "tokens": ["x", _entry()],
    }


def test_revoke(store: TokenStore) -> None:
    token = store.add("laptop")
    assert store.revoke("laptop") is True
    assert store.verify(token) is None
    assert store.revoke("laptop") is False


def test_failed_write_leaves_file_and_no_temp(
    store: TokenStore, path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.add("laptop")
    saved = path.read_bytes()

    def boom(*_args) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("kerotrack.mcp.tokens.os.replace", boom)
    with pytest.raises(OSError):
        store.add("phone")
    assert path.read_bytes() == saved
    assert list(path.parent.iterdir()) == [path]


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_file_mode(store: TokenStore, path: Path) -> None:
    store.add("laptop")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    path.chmod(0o640)
    store.add("phone")
    assert stat.S_IMODE(path.stat().st_mode) == 0o640


def test_list_has_no_hash(store: TokenStore, path: Path) -> None:
    store.add("laptop")
    digest = json.loads(path.read_text(encoding="utf-8"))["tokens"][0]["hash"]
    [item] = store.list()
    assert set(item) == {"name", "created_at", "expires_at", "expired", "servers"}
    assert digest not in item.values()


def test_list_marks_unusable_expiry_as_expired(store: TokenStore, path: Path) -> None:
    _write(path, _entry(expires_at="tomorrow"), _entry(name="old", expires_at=1.0))
    assert [item["expired"] for item in store.list()] == [True, True]


def test_list_missing_file_is_empty(store: TokenStore) -> None:
    assert store.list() == []


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # An empty working folder so that no real .env is read.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_SECRET_KEY", "0" * 64)
    monkeypatch.delenv("MCP_SERVER_NAME", raising=False)
    monkeypatch.setenv("MCP_TOKEN_FILE", str(tmp_path / "tokens.json"))
    yield monkeypatch
    reset_bootstrap_cache()


def test_cli_round_trip(cli_env, capsys: pytest.CaptureFixture) -> None:
    assert main(["mcp-token", "add", "laptop"]) == 0
    token = capsys.readouterr().out.strip()
    assert token.startswith("mcpf_")

    assert main(["mcp-token", "list"]) == 0
    listed = capsys.readouterr().out
    assert "laptop" in listed
    assert token not in listed
    assert _digest(token) not in listed

    assert main(["mcp-token", "revoke", "laptop"]) == 0
    assert main(["mcp-token", "revoke", "laptop"]) == 1

    cli_env.delenv("MCP_TOKEN_FILE")
    capsys.readouterr()
    assert main(["mcp-token", "add", "laptop"]) == 2
    assert "MCP_TOKEN_FILE" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["mcp-token", "add", "laptop", "--ttl-days", "0"],
        ["mcp-token", "add", "  "],
    ],
)
def test_cli_refusals(cli_env, capsys: pytest.CaptureFixture, argv) -> None:
    assert main(argv) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("mcp-token: ")


def test_cli_unreadable_file(
    cli_env, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    (tmp_path / "tokens.json").write_text("{", encoding="utf-8")
    for argv in (["add", "laptop"], ["list"], ["revoke", "laptop"]):
        assert main(["mcp-token", *argv]) == 2
        assert capsys.readouterr().err.startswith("mcp-token: ")
