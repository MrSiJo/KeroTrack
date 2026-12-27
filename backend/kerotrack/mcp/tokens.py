"""Bearer tokens for the MCP endpoint, kept in a small JSON file.

Only the SHA-256 of each token is stored. The file is read on every call, so
adding or revoking works at once. Anything unclear is refused.
"""

import builtins
import hashlib
import hmac
import json
import logging
import math
import os
import secrets
import stat
import tempfile
import time
from pathlib import Path

logger = logging.getLogger(__name__)

_PREFIX = "mcpf_"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _unexpired(expires_at: object) -> bool:
    if expires_at is None:
        return True
    # A bool is an int in Python, so it is ruled out by name.
    if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)):
        return False
    try:
        return math.isfinite(expires_at) and expires_at > time.time()
    except OverflowError:
        return False


class TokenStore:
    def __init__(self, path: str | Path, server_name: str) -> None:
        self._path = Path(path)
        self._server_name = server_name

    def verify(self, token: str | None) -> str | None:
        """Return the name of the token, or ``None`` if it must be refused."""
        if not isinstance(token, str) or not token or not token.isascii():
            return None
        try:
            entries = self._read()["tokens"]
        except Exception as exc:  # noqa: BLE001 : any problem means no tokens
            # The type only: a parser message can quote the file.
            logger.error(
                "MCP token file %s is unusable (%s)", self._path, type(exc).__name__
            )
            return None

        digest = _hash(token).encode("ascii")
        found = None
        # Every hash is compared, with no early exit.
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            stored = entry.get("hash")
            if not isinstance(stored, str) or not stored.isascii():
                continue
            if not hmac.compare_digest(stored.encode("ascii"), digest):
                continue
            name = entry.get("name")
            if (
                isinstance(name, str)
                and name.strip()
                and self._in_scope(entry.get("servers"))
                and _unexpired(entry.get("expires_at"))
            ):
                found = name
        return found

    def add(self, name: str, ttl_days: int | None = None) -> str:
        """Create a token and return it. This is the only time it is seen."""
        if not name.strip():
            raise ValueError("the token name must not be blank")
        if ttl_days is not None and ttl_days < 1:
            raise ValueError("ttl days must be 1 or more")
        now = time.time()
        try:
            expires_at = None if ttl_days is None else now + ttl_days * 86400
        except OverflowError:
            raise ValueError("ttl days is too large") from None

        data = self._read_for_change()
        if any(isinstance(e, dict) and e.get("name") == name for e in data["tokens"]):
            raise ValueError(f"a token named {name!r} already exists")
        token = _PREFIX + secrets.token_urlsafe(32)
        data["tokens"].append(
            {
                "name": name,
                "hash": _hash(token),
                "created_at": now,
                "expires_at": expires_at,
                "servers": [self._server_name],
            }
        )
        self._write(data)
        return token

    def revoke(self, name: str) -> bool:
        data = self._read_for_change()
        kept = [
            e
            for e in data["tokens"]
            if not (isinstance(e, dict) and e.get("name") == name)
        ]
        if len(kept) == len(data["tokens"]):
            return False
        data["tokens"] = kept
        self._write(data)
        return True

    def list(self) -> builtins.list[dict]:
        """Describe every token, without the hashes."""
        return [
            {
                "name": e.get("name"),
                "created_at": e.get("created_at"),
                "expires_at": e.get("expires_at"),
                "expired": not _unexpired(e.get("expires_at")),
                "servers": e.get("servers"),
            }
            for e in self._read_for_change()["tokens"]
            if isinstance(e, dict)
        ]

    def _in_scope(self, servers: object) -> bool:
        if servers is None:
            return True
        return isinstance(servers, builtins.list) and self._server_name in servers

    def _read(self) -> dict:
        data = json.loads(self._path.read_bytes().decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(
            data.get("tokens"), builtins.list
        ):
            raise ValueError("wrong shape")
        return data

    def _read_for_change(self) -> dict:
        """As ``_read``, but a missing file is empty and nothing else is, so
        that a damaged file is never overwritten."""
        try:
            return self._read()
        except FileNotFoundError:
            return {"tokens": []}
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(
                f"token file {self._path} is unusable ({type(exc).__name__})"
            ) from None

    def _write(self, data: dict) -> None:
        """Replace the file in one step, keeping its mode and group."""
        try:
            old = self._path.stat()
        except FileNotFoundError:
            old = None
        # mkstemp creates the file as 0600.
        fd, tmp = tempfile.mkstemp(
            dir=self._path.parent, prefix=f".{self._path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            if old is not None:
                if hasattr(os, "chown"):
                    os.chown(tmp, -1, old.st_gid)
                os.chmod(tmp, stat.S_IMODE(old.st_mode))
            os.replace(tmp, self._path)
        finally:
            Path(tmp).unlink(missing_ok=True)
