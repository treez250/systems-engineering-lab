"""Module 14 acceptance checks: a log-structured store that survives restarts and crashes."""

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

LAB = ROOT / "labs" / "14-storage-engine"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))


def load(name):
    spec = importlib.util.spec_from_file_location(name, LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


kvstore = load("kvstore")
LogKV = kvstore.LogKV


class LogKVTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.log"

    def tearDown(self):
        self.tmp.cleanup()

    def test_behaves_like_a_dict(self):
        kv = LogKV(self.path)
        kv.put(b"a", b"1")
        kv.put(b"b", b"\x00\xff binary")
        kv.put(b"a", b"2")
        kv.delete(b"b")
        kv.delete(b"never-existed")
        self.assertEqual((kv.get(b"a"), kv.get(b"b"), kv.get(b"c")), (b"2", None, None))
        self.assertEqual(kv.keys(), [b"a"])
        kv.put(b"empty", b"")
        self.assertEqual(kv.get(b"empty"), b"", "an empty value is not a delete")
        kv.close()

    def test_appends_only(self):
        kv = LogKV(self.path)
        kv.put(b"a", b"1")
        first = self.path.read_bytes()
        kv.put(b"a", b"2")
        self.assertTrue(self.path.read_bytes().startswith(first), "never rewrite old bytes: only append")
        self.assertEqual(first, kvstore.encode(b"a", b"1"), "use the record format in the docstring")
        kv.close()

    def test_reopen_rebuilds_the_index(self):
        kv = LogKV(self.path)
        for i in range(100):
            kv.put(f"k{i}".encode(), f"v{i}".encode())
        kv.put(b"k5", b"new")
        kv.delete(b"k7")
        kv.close()
        kv = LogKV(self.path)
        self.assertEqual(kv.get(b"k5"), b"new")
        self.assertIsNone(kv.get(b"k7"))
        self.assertEqual(len(kv.keys()), 99)
        kv.close()

    def test_a_torn_write_at_the_end_is_cut_off(self):
        kv = LogKV(self.path)
        kv.put(b"safe", b"value")
        kv.close()
        good_size = self.path.stat().st_size
        half = kvstore.encode(b"lost", b"this record never finished")[:15]
        with open(self.path, "ab") as f:
            f.write(half)
        kv = LogKV(self.path)
        self.assertEqual(kv.get(b"safe"), b"value")
        self.assertIsNone(kv.get(b"lost"))
        self.assertEqual(self.path.stat().st_size, good_size, "truncate the torn tail on open")
        kv.put(b"after", b"crash")
        kv.close()
        self.assertEqual(LogKV(self.path).get(b"after"), b"crash", "new writes after recovery are readable")

    def test_a_corrupt_last_record_is_detected(self):
        kv = LogKV(self.path)
        kv.put(b"one", b"1")
        kv.put(b"two", b"2")
        kv.close()
        data = bytearray(self.path.read_bytes())
        data[-1] ^= 0xFF
        self.path.write_bytes(bytes(data))
        kv = LogKV(self.path)
        self.assertEqual((kv.get(b"one"), kv.get(b"two")), (b"1", None), "check every record's CRC on open")
        kv.close()

    def test_compaction_reclaims_space_and_keeps_the_latest(self):
        kv = LogKV(self.path)
        for round_ in range(5):
            for i in range(200):
                kv.put(f"k{i}".encode(), f"round{round_}".encode() * 5)
        for i in range(50):
            kv.delete(f"k{i}".encode())
        before = kv.file_size()
        kv.compact()
        self.assertLess(kv.file_size(), before / 4)
        self.assertEqual(len(kv.keys()), 150)
        self.assertEqual(kv.get(b"k100"), b"round4" * 5)
        self.assertIsNone(kv.get(b"k10"))
        self.assertFalse(Path(str(self.path) + ".compact").exists())
        kv.close()
        self.assertEqual(LogKV(self.path).get(b"k199"), b"round4" * 5)

    def test_a_crashed_compaction_is_ignored(self):
        kv = LogKV(self.path)
        kv.put(b"a", b"1")
        kv.close()
        Path(str(self.path) + ".compact").write_bytes(b"half-written garbage")
        kv = LogKV(self.path)
        self.assertEqual(kv.get(b"a"), b"1")
        self.assertFalse(Path(str(self.path) + ".compact").exists())
        kv.close()

    def test_sync_calls_fsync(self):
        calls = []
        real = os.fsync
        os.fsync = lambda fd: calls.append(fd) or real(fd)
        try:
            kv = LogKV(self.path)
            kv.put(b"a", b"1")
            no_sync = len(calls)
            kv.put(b"b", b"2", sync=True)
            self.assertEqual(len(calls), no_sync + 1, "sync=True must fsync; sync=False must not")
            kv.close()
        finally:
            os.fsync = real


class SSTableChallengeTest(unittest.TestCase):
    def test_lookup_reads_one_block_and_ranges_are_sorted(self):
        sstable = load("sstable")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.sst"
            items = {f"k{i:05d}".encode(): f"v{i}".encode() for i in range(0, 2000, 2)}
            sstable.write_sstable(path, items)
            table = sstable.SSTable(path)
            self.assertEqual(table.get(b"k01000"), b"v1000")
            self.assertIsNone(table.get(b"k01001"), "odd keys were never written")
            self.assertIsNone(table.get(b"a"), "before the first key")
            self.assertIsNone(table.get(b"z"), "after the last key")
            table.bytes_read = 0
            table.get(b"k01500")
            per_record = len(kvstore.encode(b"k01500", b"v1500"))
            self.assertLessEqual(table.bytes_read, per_record * (sstable.BLOCK_KEYS + 1), "read one block, not the file")
            got = table.range(b"k00100", b"k00120")
            self.assertEqual([k for k, _ in got], [f"k{i:05d}".encode() for i in range(100, 120, 2)])


if __name__ == "__main__":
    unittest.main()
