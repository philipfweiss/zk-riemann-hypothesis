"""Retrieve one exact production R1CS row using an authenticated compact shard."""

import argparse
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen
import zipfile


HERE = Path(__file__).resolve().parent
SOURCE_DIGEST = 'd6a66be2702206e2b1a20bebf7096142864feac9e399a309e5e6e00353264cbc'
ROW_COUNT = 15_972_262
WIRE_COUNT = 15_747_144


def _verified(data, size, digest, name):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'length or SHA-256 mismatch for {name}')
    return data


@lru_cache(maxsize=1)
def _metadata():
    """Read the manifest and shape dictionary packaged alongside this reader."""
    raw = (HERE / 'manifest.json').read_bytes()
    pin = (HERE / 'manifest.sha256').read_text(encoding='ascii').split()[0]
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('manifest.json differs from the release SHA-256')
    manifest = json.loads(raw)
    header = manifest['header']
    if (manifest['version'] != 1 or manifest['source_sha256'] != SOURCE_DIGEST
            or header['rows'] != ROW_COUNT or header['wires'] != WIRE_COUNT):
        raise ValueError('unsupported row pack manifest')
    shape_meta = manifest['shapes']
    if shape_meta['name'] != 'shapes.json.gz':
        raise ValueError('unexpected shape dictionary name')
    data = _verified((HERE / shape_meta['name']).read_bytes(), shape_meta['bytes'],
                     shape_meta['sha256'], shape_meta['name'])
    decoded = gzip.decompress(data)
    if len(decoded) != shape_meta['raw_bytes']:
        raise ValueError('wrong uncompressed shape dictionary length')
    shapes = json.loads(decoded)
    widths = [max((term['w'] for side in ('L', 'R', 'O') for term in shape[side]),
                  default=0) for shape in shapes]
    return manifest, shapes, widths


def _zip_member(path, name, size):
    # A GitHub source ZIP includes its generated top-level directory. Matching
    # the unique basename also supports a flat, separately distributed pack ZIP.
    try:
        with zipfile.ZipFile(path) as archive:
            matches = [m for m in archive.infolist() if m.filename.rsplit('/', 1)[-1] == name]
            if len(matches) != 1:
                raise ValueError(f'expected exactly one {name} in {path}')
            member = matches[0]
            if member.file_size != size:
                raise ValueError(f'wrong size for {name} in ZIP')
            with archive.open(member) as f:
                return f.read(size + 1)
    except zipfile.BadZipFile as e:
        raise ValueError(f'invalid pack ZIP: {e}') from e


def _read_pack(meta, packs, base_url):
    name = meta['name']
    if not re.fullmatch(r'rows-\d{4}\.gz', name):
        raise ValueError('unexpected shard filename')
    size = meta['bytes']
    if base_url is not None:
        if packs is not None:
            raise ValueError('select either local packs or a base URL')
        base = urlsplit(base_url)
        if base.scheme not in ('http', 'https') or not base.netloc or base.query or base.fragment:
            raise ValueError('base URL must be an HTTP(S) directory URL')
        with urlopen(base_url.rstrip('/') + '/' + name, timeout=60) as response:
            data = response.read(size + 1)
    else:
        source = Path(packs) if packs is not None else HERE / 'packs'
        if source.is_file():
            data = _zip_member(source, name, size)
        else:
            path = source / name
            if not path.is_file() and (source / 'packs' / name).is_file():
                path = source / 'packs' / name
            if not path.is_file():
                raise FileNotFoundError(f'{path} missing; supply --packs or --base-url')
            with path.open('rb') as f:
                data = f.read(size + 1)
    _verified(data, size, meta['sha256'], name)
    raw = gzip.decompress(data)
    if len(raw) != meta['raw_bytes']:
        raise ValueError(f'wrong uncompressed size for {name}')
    return raw


def _uleb(data, offset):
    n = 0
    for shift in range(0, 35, 7):
        if offset >= len(data):
            raise ValueError('truncated row pack integer')
        b = data[offset]
        offset += 1
        n |= (b & 127) << shift
        if b < 128:
            if shift and b == 0:
                raise ValueError('noncanonical row pack integer')
            return n, offset
    raise ValueError('row pack integer overflow')


def _decode(raw, skip, shapes, widths, wire_count):
    # Deltas have separate histories for each (shape ID, wire alias) pair.
    # They reset at the start of each shard. Zero is the global constant wire.
    history = {}
    offset = 0
    for _ in range(skip + 1):
        shape, offset = _uleb(raw, offset)
        if shape >= len(shapes):
            raise ValueError('invalid shape ID')
        state = history.get(shape)
        if state is None:
            state = history[shape] = [0] * (widths[shape] + 1)
        for alias in range(1, len(state)):
            d, offset = _uleb(raw, offset)
            state[alias] += (d >> 1) ^ -(d & 1)
            if not 0 < state[alias] < wire_count:
                raise ValueError('out-of-range global wire ID')
    return shapes[shape], state


def load_row(index, *, packs=None, base_url=None):
    """Return (header, row) for the graph compiler. Fetch at most one HTTP shard.

    `packs` may be a directory of rows-*.gz or a ZIP containing the shard.
    `base_url` is the HTTP(S) directory containing rows-*.gz. The manifest and
    shared shapes always come from this reader's verified local release.
    """
    if type(index) is not int or not 0 <= index < ROW_COUNT:
        raise ValueError(f'row must be an integer from 0 through {ROW_COUNT - 1}')
    manifest, shapes, widths = _metadata()
    block = index // manifest['rows_per_pack']
    meta = manifest['packs'][block]
    skip = index - meta['start']
    if meta['name'] != f'rows-{block:04d}.gz' or not 0 <= skip < meta['rows']:
        raise ValueError('row absent from expected shard')
    raw = _read_pack(meta, packs, base_url)
    shape, state = _decode(raw, skip, shapes, widths, WIRE_COUNT)
    row = {'i': index}
    for side in ('L', 'R', 'O'):
        row[side] = [{'w': state[t['w']], 'c': t['c']} for t in shape[side]]
    return manifest['header'].copy(), row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('row', type=int)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--packs', type=Path, help='directory of compressed shards, or a ZIP archive')
    group.add_argument('--base-url', help='HTTP(S) directory containing rows-*.gz')
    args = p.parse_args()
    try:
        values = load_row(args.row, packs=args.packs, base_url=args.base_url)
    except (ValueError, OSError, EOFError) as e:
        p.exit(1, f'error: {e}\n')
    for obj in values:
        print(json.dumps(obj, separators=(',', ':')))


if __name__ == '__main__':
    main()
