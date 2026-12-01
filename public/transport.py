"""Obtain the redacted solution from a *prefix* of the published Zstd stream.

The omitted final compressed block contains the published assembly. An ordinary
Zstd decompressor can read our replacement frame. It has the same dictionary
and window, a new content size, and no optional XXH64 checksum. The release
pins both its SHA-256 and its uncompressed export SHA-256.
"""

from hashlib import sha256
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen

from project import appendix

HERE = Path(__file__).resolve().parent
SOURCE = "https://math.mit.edu/~drew/shortgrh/readable-solution.ndjson.zst"
SOURCE_SIZE = 573_753_074
PREFIX_BYTES = 573_744_648
PREFIX_SHA = "0db02234453de20ee17fd9a1c7fac5ddf9429ae256aa40d01cbb2b95d23cb6be"
PUBLIC_TAIL_SHA = "cae69f68daa73da89bc88aeb972842a2a2e108a5ea09c55a927ba7ef162f825e"
ORIGINAL_HEADER = bytes.fromhex("28b52ffdc4607ce8600b01000000")
PUBLIC_HEADER = bytes.fromhex("28b52ffdc060c239600b01000000")
FRAME_SIZE = 573_759_437
FRAME_SHA = "f36de9898f3d371add62c8a4889e2954bc6c174c409fff969e8bdb700e2f7244"


def frame_from_prefix(source, write):
    """The input ends at a complete compressed block. Read exactly that prefix."""
    if source.read(len(ORIGINAL_HEADER)) != ORIGINAL_HEADER:
        raise ValueError("unexpected source Zstd header")
    original = sha256(ORIGINAL_HEADER)
    projected = sha256()
    size = 0

    def emit(b):
        nonlocal size
        projected.update(b)
        size += len(b)
        write(b)

    emit(PUBLIC_HEADER)
    remaining = PREFIX_BYTES - len(ORIGINAL_HEADER)
    while remaining:
        chunk = source.read(min(4 << 20, remaining))
        if not chunk:
            raise ValueError("truncated compressed public prefix")
        original.update(chunk)
        emit(chunk)
        remaining -= len(chunk)
    if original.hexdigest() != PREFIX_SHA:
        raise ValueError("incorrect SHA-256 of published public prefix")
    public_tail = (HERE / "public-last-block.bin").read_bytes()
    if len(public_tail) != 6819 or sha256(public_tail).hexdigest() != PUBLIC_TAIL_SHA:
        raise ValueError("incorrect public remainder")
    last = public_tail + appendix("solution")
    if len(last) > (128 << 10):
        raise ValueError("public appendix exceeds one raw Zstd block")
    # Low bit marks the last block; the block-type bits are zero (raw).
    emit(((len(last) << 3) | 1).to_bytes(3, "little") + last)
    if size != FRAME_SIZE or projected.hexdigest() != FRAME_SHA:
        raise ValueError("compressed public projection differs from the release")


def download_frame(write):
    end = PREFIX_BYTES - 1
    req = Request(
        SOURCE, headers={"Range": f"bytes=0-{end}", "Accept-Encoding": "identity"}
    )
    with urlopen(req, timeout=180) as response:
        expected = f"bytes 0-{end}/{SOURCE_SIZE}"
        if (
            response.status != 206
            or response.headers.get("Content-Range") != expected
            or response.headers.get("Content-Encoding", "identity") != "identity"
        ):
            # In particular do not read the body of a response offering the unredacted file.
            raise ValueError(
                "server did not return exactly the requested public byte range"
            )
        length = response.headers.get("Content-Length")
        if length is not None and int(length) != PREFIX_BYTES:
            raise ValueError("incorrect length for public byte range")
        frame_from_prefix(response, write)


def acquire_solution(cache):
    path = Path(cache) / "public-solution.ndjson.zst"
    if path.exists():
        if path.stat().st_size != FRAME_SIZE:
            raise ValueError("incorrect existing public frame size")
        digest = sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(4 << 20), b""):
                digest.update(chunk)
        if digest.hexdigest() != FRAME_SHA:
            raise ValueError("incorrect existing public frame SHA-256")
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        pending = Path(f.name)
    try:
        with pending.open("wb") as out:
            download_frame(out.write)
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)
    return path
