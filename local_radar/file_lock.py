"""Non-blocking local file lock. The OS releases it if the process exits."""
from contextlib import contextmanager
import os


class WriterBusy(RuntimeError):
    pass


@contextmanager
def writer_lock(path, error=WriterBusy, message="Another scan is using this folder."):
    # Permanent lock file; OS releases lock on process exit. Do not unlink:
    # unlinking it could permit locking a different physical file.
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a+b") as lock:
        lock.seek(0, os.SEEK_END)
        if not lock.tell():
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise error(message) from exc
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise error(message) from exc
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
