import unittest

from src.hash_table import HashTable


class HashTableTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
