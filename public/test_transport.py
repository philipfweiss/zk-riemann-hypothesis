"""A server must not be allowed to deliver the unredacted proof by ignoring Range."""
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transport


class ForbiddenBody(io.BytesIO):
    def __init__(self, status, range_value):
        super().__init__()
        self.status = status
        self.headers = {'Content-Range': range_value}

    def read(self, n=-1):
        raise AssertionError('verifier attempted to consume an unsafe response')


class TestTransport(unittest.TestCase):
    def test_rejects_full_response_before_reading_body(self):
        with patch.object(transport, 'urlopen', return_value=ForbiddenBody(200, None)):
            with self.assertRaisesRegex(ValueError, 'public byte range'):
                transport.download_frame(lambda _: None)

    def test_rejects_late_or_unspecified_bytes_before_reading_body(self):
        with patch.object(transport, 'urlopen', return_value=ForbiddenBody(206, 'bytes 0-573753073/573753074')):
            with self.assertRaisesRegex(ValueError, 'public byte range'):
                transport.download_frame(lambda _: None)

    def test_truncated_public_header(self):
        with self.assertRaisesRegex(ValueError, 'Zstd header'):
            transport.frame_from_prefix(io.BytesIO(b'x'), lambda _: None)


if __name__ == '__main__':
    unittest.main()
