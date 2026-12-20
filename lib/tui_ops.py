"""Background file operations with progress and cancellation."""
import errno
import os
import shutil
import stat
import subprocess
import time

TRASH_BATCH = 8
TRASH_TIMEOUT = 15.0


class Cancelled(Exception):
    """Raised inside a worker when the user cancels a running task."""


def _check(task):
    if task is not None and task.cancel.is_set():
        raise Cancelled()


def _report(task, state):
    if task is None:
        return
    text = state.get("status", "")
    nbytes = state.get("bytes", 0)
    if nbytes >= 1024 * 1024:
        text = f"{text} · {nbytes / (1024 * 1024):.1f} MB"
    task.progress(state.get("done", 0), state.get("total", 0), text)


def unique_destination(path):
    directory = os.path.dirname(path) or "."
    base = os.path.basename(path)
    stem, ext = os.path.splitext(base)
    for number in range(1, 1000):
        label = " (copy)" if number == 1 else f" (copy {number})"
        candidate = os.path.join(directory, f"{stem}{label}{ext}")
        if not os.path.lexists(candidate):
            return candidate
    raise OSError("could not find a free copy name")


def _unique_sibling(path, tag):
    directory = os.path.dirname(path) or "."
    base = os.path.basename(path)
    if len(base) > 48:
        base = base[:40]
    for number in range(1000):
        candidate = os.path.join(
            directory, f".{base}.nd-{tag}-{os.getpid()}-{number}")
        if not os.path.lexists(candidate):
            return candidate
    raise OSError("could not find a staging name")


def _copy_file(src, dst, task, state):
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while True:
            _check(task)
            chunk = fin.read(1024 * 1024)
            if not chunk:
                break
            fout.write(chunk)
            state["bytes"] = state.get("bytes", 0) + len(chunk)
            _report(task, state)
    try:
        shutil.copystat(src, dst, follow_symlinks=False)
    except OSError:
        pass


def copy_path(src, dst, task=None, state=None):
    if state is None:
        state = {"done": 0, "total": 1, "bytes": 0,
                 "status": f"Copying {os.path.basename(src.rstrip(os.sep)) or src}"}
    _check(task)
    lst = os.lstat(src)
    mode = lst.st_mode
    if stat.S_ISLNK(mode):
        os.symlink(os.readlink(src), dst)
    elif stat.S_ISDIR(mode):
        os.makedirs(dst, exist_ok=True)
        with os.scandir(src) as entries:
            for item in entries:
                _check(task)
                copy_path(item.path, os.path.join(dst, item.name), task, state)
        try:
            shutil.copystat(src, dst, follow_symlinks=False)
        except OSError:
            pass
    elif stat.S_ISREG(mode):
        _copy_file(src, dst, task, state)
    else:
        raise OSError(f"not a regular file: {os.path.basename(src)}")


def remove_path(path):
    try:
        lst = os.lstat(path)
    except FileNotFoundError:
        return
    if stat.S_ISDIR(lst.st_mode) and not stat.S_ISLNK(lst.st_mode):
        shutil.rmtree(path)
    else:
        os.unlink(path)


def move_path(src, dst, task=None, state=None):
    if state is None:
        state = {"done": 0, "total": 1, "bytes": 0,
                 "status": f"Moving {os.path.basename(src.rstrip(os.sep)) or src}"}
    _check(task)
    lst = os.lstat(src)
    if stat.S_ISLNK(lst.st_mode) or stat.S_ISDIR(lst.st_mode) or stat.S_ISREG(lst.st_mode):
        try:
            os.rename(src, dst)
            state["bytes"] = state.get("bytes", 0) + (lst.st_size if stat.S_ISREG(lst.st_mode) else 1)
            _report(task, state)
            return
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            _check(task)
    copy_path(src, dst, task, state)
    remove_path(src)


def _swap_into_place(staging, dest):
    backup = None
    if os.path.lexists(dest):
        backup = _unique_sibling(dest, "backup")
        os.rename(dest, backup)
    try:
        os.rename(staging, dest)
    except OSError:
        if backup is not None:
            try:
                os.rename(backup, dest)
            except OSError:
                pass
        raise
    if backup is not None:
        try:
            remove_path(backup)
        except OSError:
            pass


def _inside_itself(src, dest):
    src_abs = os.path.abspath(src)
    dest_abs = os.path.abspath(dest)
    return dest_abs == src_abs or dest_abs.startswith(src_abs + os.sep)


def paste_items(task, op, paths, dest_dir, policy="skip"):
    """Copy or move paths into dest_dir. policy is skip, replace or keep."""
    total = len(paths)
    done = 0
    moved = []
    failed = []
    skipped = 0
    cancelled = False
    verb = "Moving" if op == "cut" else "Copying"
    for src in paths:
        if task is not None and task.cancel.is_set():
            cancelled = True
            break
        base = os.path.basename(src.rstrip(os.sep)) or src
        if task is not None:
            task.progress(done, total, f"{verb} {base}")
        if not os.path.lexists(src):
            failed.append(f"{base} (missing)")
            done += 1
            continue
        dest = os.path.join(dest_dir, base)
        src_abs = os.path.abspath(src)
        dest_abs = os.path.abspath(dest)
        if dest_abs == src_abs:
            failed.append(f"{base} (same folder)")
            done += 1
            continue
        is_dir_src = os.path.isdir(src) and not os.path.islink(src)
        if is_dir_src and dest_abs.startswith(src_abs + os.sep):
            failed.append(f"{base} (inside itself)")
            done += 1
            continue
        exists = os.path.lexists(dest)
        if exists:
            if policy == "skip":
                skipped += 1
                done += 1
                continue
            if policy == "keep":
                dest = unique_destination(dest)
                exists = False
        state = {"done": done, "total": total, "bytes": 0,
                 "status": f"{verb} {base}"}

        if policy == "replace" and exists:
            staging = _unique_sibling(dest, "stage")
            try:
                same_device = os.stat(src).st_dev == os.stat(dest_dir).st_dev
            except OSError:
                same_device = False
            try:
                if op == "cut" and same_device:
                    move_path(src, staging, task, state)
                    remove_after = False
                else:
                    copy_path(src, staging, task, state)
                    remove_after = op == "cut"
                _swap_into_place(staging, dest)
                if remove_after:
                    remove_path(src)
                if op == "cut":
                    moved.append(src)
                done += 1
                if task is not None:
                    task.progress(done, total, state.get("status", ""))
            except Cancelled:
                cancelled = True
                if os.path.lexists(staging):
                    try:
                        remove_path(staging)
                    except OSError:
                        pass
                break
            except Exception as exc:
                restored = False
                if op == "cut" and os.path.lexists(staging) and not os.path.lexists(src):
                    try:
                        os.rename(staging, src)
                        restored = True
                    except OSError:
                        pass
                if (os.path.lexists(staging) and
                        (op != "cut" or restored or os.path.lexists(src))):
                    try:
                        remove_path(staging)
                    except OSError:
                        pass
                detail = getattr(exc, "strerror", None) or str(exc)
                failed.append(f"{base} ({detail})")
                done += 1
            continue

        created = not os.path.lexists(dest)
        try:
            if op == "cut":
                move_path(src, dest, task, state)
                moved.append(src)
            else:
                copy_path(src, dest, task, state)
            done += 1
            if task is not None:
                task.progress(done, total, state.get("status", ""))
        except Cancelled:
            cancelled = True
            if created:
                try:
                    remove_path(dest)
                except OSError:
                    pass
            break
        except Exception as exc:
            if created:
                try:
                    remove_path(dest)
                except OSError:
                    pass
            detail = getattr(exc, "strerror", None) or str(exc)
            failed.append(f"{base} ({detail})")
            done += 1
    return {
        "done": done, "total": total, "failed": failed, "skipped": skipped,
        "cancelled": cancelled, "moved": moved,
    }


def _gio_trash(paths, task=None):
    argv = ["gio", "trash", "--"] + list(paths)
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    except OSError as exc:
        raise RuntimeError(str(exc))
    deadline = time.monotonic() + TRASH_TIMEOUT
    while True:
        try:
            _out, err = proc.communicate(timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            if task is not None and task.cancel.is_set():
                proc.terminate()
                try:
                    proc.communicate(timeout=0.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                raise Cancelled()
            if time.monotonic() >= deadline:
                proc.kill()
                proc.communicate()
                raise RuntimeError("gio trash timed out")
    if proc.returncode != 0:
        detail = (err or "").strip().splitlines()
        raise RuntimeError(detail[0] if detail else f"gio exit {proc.returncode}")


def trash_items(task, paths):
    total = len(paths)
    done = 0
    trashed = []
    failed = []
    cancelled = False
    index = 0
    while index < len(paths):
        if task is not None and task.cancel.is_set():
            cancelled = True
            break
        batch = paths[index:index + TRASH_BATCH]
        index += len(batch)
        name = os.path.basename(batch[0].rstrip(os.sep)) or batch[0]
        if task is not None:
            task.progress(done, total, f"Trashing {name}")
        try:
            _gio_trash(batch, task)
            trashed.extend(batch)
            done += len(batch)
            continue
        except Cancelled:
            cancelled = True
            break
        except Exception:
            remaining = [p for p in batch if os.path.lexists(p)]
            already = [p for p in batch if p not in remaining]
            if already:
                trashed.extend(already)
                done += len(already)
            if not remaining:
                continue
            batch = remaining
        for path in batch:
            if task is not None and task.cancel.is_set():
                cancelled = True
                break
            item = os.path.basename(path.rstrip(os.sep)) or path
            try:
                _gio_trash([path], task)
                trashed.append(path)
            except Cancelled:
                cancelled = True
                break
            except Exception as exc:
                failed.append(f"{item} ({exc})")
            done += 1
        if cancelled:
            break
    return {
        "done": done, "total": total, "failed": failed,
        "cancelled": cancelled, "trashed": trashed,
    }


def write_clipboard(text, timeout=3):
    commands = []
    if os.environ.get("WAYLAND_DISPLAY"):
        commands.append(["wl-copy"])
    commands.extend([
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["wl-copy"],
    ])
    seen = set()
    for cmd in commands:
        if cmd[0] in seen or not shutil.which(cmd[0]):
            continue
        seen.add(cmd[0])
        try:
            subprocess.run(cmd, input=text, text=True, timeout=timeout,
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=True)
            return True
        except Exception:
            continue
    return False
