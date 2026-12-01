#!/usr/bin/env python3
"""Validate the public exports and every pinned import signature with con-ron."""

import argparse
from contextlib import contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from project import INPUTS, project
from transport import acquire_solution

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text())
ARCHIVE_URL = "https://math.mit.edu/~drew/shortgrh/"
CHECKER_HASH = "81bcc89cc50b62748fdfb1aff5421fb34f615e980f6b96dacb71fb46b51ba5dd"
COMPRESSED = {
    "challenge": "ddc9f046c1f4f60954fad7e903075016488385fdccd3f571495a6250b7a15a05",
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(cache, name, url, expected):
    target = cache / name
    if target.exists():
        if digest(target) != expected:
            raise ValueError(f"cache SHA-256 mismatch: {target}")
        return target
    staged = None
    try:
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as f:
            staged = Path(f.name)
            print(f"Downloading {name}", file=sys.stderr, flush=True)
            with urlopen(url, timeout=120) as src:
                shutil.copyfileobj(src, f, 2**20)
        if digest(staged) != expected:
            raise ValueError(f"download SHA-256 mismatch: {name}")
        os.replace(staged, target)
    finally:
        if staged:
            staged.unlink(missing_ok=True)
    return target


def build_checker(cache, work):
    commit = MANIFEST["con_ron_commit"]
    src = work / "src"
    src.mkdir()
    archive = fetch(
        cache,
        f"con-ron-{commit}.tar.gz",
        f"https://codeload.github.com/leanprover/con-ron/tar.gz/{commit}",
        CHECKER_HASH,
    )
    subprocess.run(
        ["tar", "-xzf", str(archive), "--strip-components=1", "-C", str(src)],
        check=True,
    )
    with (HERE / "checker.patch").open("rb") as patch:
        subprocess.run(["patch", "-p1", "--fuzz=0"], cwd=src, stdin=patch, check=True)
    target = cache / "checker-build"
    subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--release",
            "--bin",
            "con-ron",
            "--target-dir",
            str(target),
        ],
        cwd=src,
        check=True,
    )
    return target / "release/con-ron"


@contextmanager
def source_bytes(path):
    if path.suffix != ".zst":
        with path.open("rb") as f:
            yield f
        return
    p = subprocess.Popen(
        ["zstd", "-dc", "--long=30", "--", str(path)], stdout=subprocess.PIPE
    )
    try:
        yield p.stdout
        p.stdout.close()
        if p.wait():
            raise ValueError("zstd decompression failed")
    finally:
        p.stdout.close()
        if p.poll() is None:
            p.kill()
            p.wait()


def choose_source(cache, part, public_only):
    base = f"split-{part}.ndjson"
    for suffix in ("", ".zst"):
        path = cache / (base + suffix)
        if path.is_file():
            return path, True
    if part == "solution":
        if public_only and not (cache / "public-solution.ndjson.zst").is_file():
            raise ValueError(
                f"public-only mode requires {base}, {base}.zst, or public-solution.ndjson.zst"
            )
        # Even ordinary online verification never requests the withheld upstream
        # suffix. acquire_solution validates the HTTP range and content digest.
        return acquire_solution(cache), True
    if public_only:
        raise ValueError(f"public-only mode requires {base} or {base}.zst in the cache")
    upstream = INPUTS[part][0]
    path = cache / upstream
    if path.is_file():
        return path, False
    zipped = upstream + ".zst"
    return fetch(cache, zipped, ARCHIVE_URL + zipped, COMPRESSED[part]), False


def emit_public(part, source, already_projected, write):
    with source_bytes(source) as reader:
        if already_projected:
            size = 0
            h = hashlib.sha256()
            for data in iter(lambda: reader.read(4 << 20), b""):
                h.update(data)
                size += len(data)
                write(data)
            result = {"bytes": size, "sha256": h.hexdigest()}
        else:
            result = project(part, reader, write)
    if result != MANIFEST[part]:
        raise ValueError(f"projected public {part} digest/length mismatch")


def write_fifo(path, consumer):
    while consumer.poll() is None:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
        except OSError as e:
            if e.errno != errno.ENXIO:
                raise
            time.sleep(0.05)
            continue
        os.set_blocking(fd, True)
        return os.fdopen(fd, "wb")
    raise ValueError("checker exited before opening both public inputs")


def verify(checker, inputs, work):
    resource.setrlimit(
        resource.RLIMIT_STACK, (resource.getrlimit(resource.RLIMIT_STACK)[1],) * 2
    )
    order = ("challenge", "solution")
    pipes = [work / f"{part}.ndjson" for part in order]
    for fifo in pipes:
        os.mkfifo(fifo, 0o600)
    with tempfile.TemporaryFile() as log:
        p = subprocess.Popen(
            [str(checker), "--verified", "--compare", *map(str, pipes)],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            for part, fifo in zip(order, pipes):
                with write_fifo(fifo, p) as out:
                    emit_public(part, *inputs[part], out.write)
            status = p.wait()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            log.seek(0)
            message = log.read().decode("utf-8", "replace")
            print(message, end="", flush=True)
    if status:
        raise ValueError(f"public kernel check failed, exit {status}")
    rows = message.splitlines()
    required = ["con-ron: prepared public solution passed three-axiom policy"] + [
        f"con-ron: axiom {i['wrapper']} justified by the solution"
        for i in MANIFEST["imports"]
    ]
    if sorted(r for r in rows if r.endswith(" justified by the solution")) != sorted(
        required[1:]
    ):
        raise ValueError("unexpected set of justified public imports")
    for verdict in required:
        if rows.count(verdict) != 1:
            raise ValueError(f"missing or duplicate kernel verdict: {verdict}")
    print("Public premises authenticated and kernel-checked.", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument(
        "--public-only",
        action="store_true",
        help="accept only preprojected public data, never open either original proof export",
    )
    args = ap.parse_args()
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    inputs = {part: choose_source(cache, part, args.public_only) for part in INPUTS}
    with tempfile.TemporaryDirectory(prefix="zk-rh-public-", dir=cache) as tmp:
        work = Path(tmp)
        checker = build_checker(cache, work)
        verify(checker, inputs, work)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(f"public verification failed: {e}")
