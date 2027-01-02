"""Publish a run's draft and its metadata under one directory lock."""

import hashlib
import json
import os
import shutil
import tempfile
import uuid
from contextlib import contextmanager, suppress
from pathlib import Path

IDENTITY_FILE = "article_identity.json"
LOG_FILE = "followup_generation_log.json"
_PENDING = ".followup-pending"
_DRAFT = "draft.md"
_METADATA = (IDENTITY_FILE, LOG_FILE)


def saved_bytes(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


@contextmanager
def locked_followups(directory, *, reading=False):
    """A reader may have to finish a rollback left by another process."""
    if os.name == "nt":
        import msvcrt

        lock_path = directory / ".followups.lock"
        if reading and not lock_path.exists() and not (directory / _PENDING).exists():
            yield
            return
        with lock_path.open("rb" if reading and lock_path.exists() else "a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            _recover(directory / _PENDING)
            yield
    else:
        import fcntl

        fd = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            _recover(directory / _PENDING)
            yield
        finally:
            os.close(fd)


def _digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _rollback(pending, metadata):
    """Undo only this save's replacements. A second recovery may pick up midway."""
    failed = []
    for name in reversed(_METADATA):
        old, new = metadata[name]
        if old == new or (pending / name).exists():
            continue
        target = pending.parent / name
        backup = pending / (name + ".bak")
        try:
            current = _digest(saved_bytes(target))
            if current == old:
                continue
            if current != new or _digest(saved_bytes(backup)) != old:
                failed.append(name)
                continue
            if old is None:
                target.unlink()
            else:
                backup.replace(target)
        except OSError:
            failed.append(name)
    if failed:
        raise OSError(f"无法恢复 {', '.join(failed)}，请检查恢复文件 {pending}")


def _discard(pending):
    # Retire the whole directory before deleting files so interrupted cleanup
    # can never be mistaken for a partly published draft.
    retired = pending.with_name(f".followup-done-{uuid.uuid4().hex}")
    pending.rename(retired)
    shutil.rmtree(retired, ignore_errors=True)


def _recover(pending):
    if not pending.exists():
        return
    try:
        if pending.is_symlink():
            raise ValueError
        record = json.loads((pending / "recovery.json").read_bytes())
        if record["version"] != 1:
            raise ValueError
        metadata = record["metadata"]
        for name in _METADATA:
            old, new = metadata[name]
            if not isinstance(new, str) or (old is not None and not isinstance(old, str)):
                raise ValueError
        # The last rename removes its staged source as it publishes the draft.
        if (pending / _DRAFT).exists():
            _rollback(pending, metadata)
        _discard(pending)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise OSError(f"上次草稿保存中断，请检查恢复文件 {pending}。{exc}") from exc


def publish_followups(draft_path, original, content, metadata):
    """Prepare all rollback data before exposing a single changed file."""
    directory = draft_path.parent
    pending = directory / _PENDING
    updates = {
        path: (old, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        for path, (old, data) in metadata.items()
    }
    fingerprints = {p.name: (_digest(old), _digest(new)) for p, (old, new) in updates.items()}
    record = {"version": 1, "metadata": fingerprints}
    staging = Path(tempfile.mkdtemp(dir=directory, prefix=".followup-"))
    try:
        for path, (old, new) in updates.items():
            if old == new:
                continue
            staged = staging / path.name
            staged.write_bytes(new)
            staged.chmod(0o600)
            if old is not None:
                backup = staging / (path.name + ".bak")
                backup.write_bytes(old)
                backup.chmod(0o600)
        # Even an identical retry has a final check before the log is committed.
        (staging / _DRAFT).write_bytes(content if original != content else b"")
        (staging / _DRAFT).chmod(0o600)
        (staging / "recovery.json").write_text(json.dumps(record), encoding="utf-8")
        staging.rename(pending)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    try:
        for path, (old, new) in updates.items():
            # External editors do not participate in the directory lock.
            if saved_bytes(path) != old:
                raise OSError("保存期间文件已改变，请重新读取后再试")
            if old != new:
                (pending / path.name).replace(path)
        path = draft_path
        if saved_bytes(draft_path) != original:
            raise OSError("保存期间原稿已被编辑，请重新读取后再试")
        if original != content:
            (pending / _DRAFT).replace(draft_path)
        else:
            (pending / _DRAFT).unlink()
    except OSError as exc:
        _rollback(pending, fingerprints)
        _discard(pending)
        raise OSError(f"保存 {path.name} 失败，未替换草稿。{exc}") from exc
    # A failed cleanup after a completed save can be retried on the next open.
    with suppress(OSError):
        _discard(pending)
