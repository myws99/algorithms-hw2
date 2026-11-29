import subprocess
import sys
import unittest
from unittest.mock import patch

from src.hash_table import HashTable, LinearProbingHashTable


class HashTableTests(unittest.TestCase):
    table_class = HashTable

    def setUp(self):
        table_class_patcher = patch(f"{__name__}.HashTable", self.table_class)
        table_class_patcher.start()
        self.addCleanup(table_class_patcher.stop)

    def test_empty_table_lookup_and_delete(self):
        table = HashTable(5)

        self.assertIsNone(table.get("missing"))
        self.assertFalse(table.delete("missing"))

    def test_colliding_keys_are_stored_in_the_same_bucket(self):
        table = HashTable(3)

        # "a" and "d" both hash to bucket 1 when M is 3.
        table.insert("a", "first")
        table.insert("d", "second")

        self.assertEqual(table.get("a"), "first")
        self.assertEqual(table.get("d"), "second")

    def test_inserting_the_same_key_updates_its_value(self):
        table = HashTable(5)
        table.insert("key", "old")

        table.insert("key", "new")

        self.assertEqual(table.get("key"), "new")

    def test_deleting_a_missing_key_returns_false(self):
        table = HashTable(5)
        table.insert("present", "value")

        self.assertFalse(table.delete("missing"))
        self.assertEqual(table.get("present"), "value")

    def test_more_keys_than_buckets_can_all_be_retrieved(self):
        bucket_count = 3
        table = HashTable(bucket_count)
        entries = [(f"key-{index}", f"value-{index}") for index in range(8)]

        for key, value in entries:
            table.insert(key, value)

        for key, value in entries:
            with self.subTest(key=key):
                self.assertEqual(table.get(key), value)

    def test_hash_key_matches_a_direct_horner_calculation(self):
        bucket_count = 7
        key = "abc"
        expected = 0
        for character in key:
            expected = (expected * 31 + ord(character)) % bucket_count

        table = HashTable(bucket_count)

        self.assertEqual(table.hash_key(key), expected)


class LinearProbingHashTableTests(HashTableTests):
    table_class = LinearProbingHashTable

    @unittest.skip("linear probing tables have a fixed capacity")
    def test_more_keys_than_buckets_can_all_be_retrieved(self):
        pass

    def test_probe_wraps_from_last_bucket_to_first(self):
        table = self.table_class(3)

        table.insert("b", "last bucket")
        table.insert("e", "wrapped bucket")

        self.assertEqual(table.get("b"), "last bucket")
        self.assertEqual(table.get("e"), "wrapped bucket")

    def test_inserting_a_new_key_into_a_full_table_raises_overflow(self):
        table = self.table_class(2)
        table.insert("a", "first")
        table.insert("b", "second")

        with self.assertRaises(OverflowError):
            table.insert("c", "third")

    def test_missing_lookup_in_a_full_table_returns_none(self):
        code = (
            "from src.hash_table import LinearProbingHashTable\n"
            "table = LinearProbingHashTable(2)\n"
            "table.insert('a', 'first')\n"
            "table.insert('b', 'second')\n"
            "print(table.get('missing'))\n"
        )

        result = subprocess.run(
            [sys.executable, "-c", code],
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        )

        self.assertEqual(result.stdout.strip(), "None")

    def test_lookup_after_deleting_a_key_in_the_probe_sequence(self):
        table = self.table_class(3)
        table.insert("b", "first")
        table.insert("e", "deleted")
        table.insert("h", "after deleted key")

        self.assertTrue(table.delete("e"))

        self.assertEqual(table.get("b"), "first")
        self.assertEqual(table.get("h"), "after deleted key")


if __name__ == "__main__":
    unittest.main()
