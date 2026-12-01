from contextlib import contextmanager
import socket
import threading
import unittest

import gmw

G = {"n": 4, "edges": [[0, 1], [0, 2], [1, 2], [2, 3]]}
COLORS = [0, 1, 2, 0]
BINDING = b"unit test for strict release decoding"


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst = gmw.Instance.build(G, BINDING)
        cls.proof = gmw.issue(G, COLORS, BINDING)

    def test_genuine_randomized_proofs(self):
        gmw.verify(G, BINDING, self.proof)
        second = gmw.issue(G, COLORS, BINDING)
        self.assertNotEqual(second, self.proof)
        gmw.verify(G, BINDING, second)

    def test_binds_entire_external_policy(self):
        with self.assertRaises(gmw.Invalid):
            gmw.verify(G, b"another statement", self.proof)
        changed = {"n": 4, "edges": [[0, 1], [0, 2], [1, 3], [2, 3]]}
        with self.assertRaises(gmw.Invalid):
            gmw.verify(changed, BINDING, self.proof)

    def test_pointwise_tamper_fails(self):
        roots_offset = len(gmw.MAGIC) + 32 + 4 + 32
        responses = roots_offset + self.inst.rounds * 32
        for label, byte in [
            ("nonce", roots_offset - 1),
            ("root", roots_offset),
            ("colour", responses),
            ("salt", responses + 2),
            ("path", responses + 33),
            ("last path", len(self.proof) - 1),
        ]:
            with self.subTest(label=label):
                bad = bytearray(self.proof)
                bad[byte] ^= 1
                with self.assertRaises(gmw.Invalid):
                    gmw.verify(G, BINDING, bad)

    def test_malformed_rejections(self):
        for bad in (self.proof[:-1], self.proof + b"\0", b""):
            with self.assertRaises(gmw.Invalid):
                gmw.verify(G, BINDING, bad)
        for invalid in ([0, 0, 1, 0], [0, 1, 3, 0]):
            with self.assertRaises(gmw.Invalid):
                gmw.issue(G, invalid, BINDING)
        with self.assertRaises(gmw.Invalid):
            gmw.Instance.build({"n": 4, "edges": [[0, 1], [0, 1]]}, BINDING)

    def test_actual_live_round_trips(self):
        errors = []
        with _duplex() as (left, right):

            def prover():
                try:
                    gmw.live_prover(G, COLORS, BINDING, left, left)
                except Exception as exc:
                    errors.append(exc)

            worker = threading.Thread(target=prover)
            worker.start()
            rounds = gmw.live_verifier(G, BINDING, right, right)
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
            self.assertFalse(errors)
            self.assertEqual(rounds, self.inst.rounds)


@contextmanager
def _duplex():
    a, b = socket.socketpair()
    with a, b, a.makefile("rwb") as left, b.makefile("rwb") as right:
        yield left, right


if __name__ == "__main__":
    unittest.main()
